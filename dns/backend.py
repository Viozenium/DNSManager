import ctypes
import ipaddress
import os
import platform
import shutil
import subprocess

OS = platform.system()

# --------------------------------------------------------------------
# Costanti

EMPTY = "—"
PERMISSION_MESSAGE = "Esegui come Amministratore o con sudo."

RESOLV_CONF = "/etc/resolv.conf"
RESOLV_BACKUP = "/etc/resolv.conf.dnsmanager.bak"
RESOLV_MARKER = "# DNS Manager"
RESOLVED_STUB = "127.0.0.53"
RESOLVED_UPSTREAM = "/run/systemd/resolve/resolv.conf"
PROC_ROUTE = "/proc/net/route"

# Corrispondenza IPv4 -> IPv6 dei provider noti. Senza impostare anche l'IPv6 il sistema
# può continuare a usare il DNS IPv6 del router, ignorando quello scelto.
IPV6_EQUIVALENTS = {
    "8.8.8.8": "2001:4860:4860::8888",
    "8.8.4.4": "2001:4860:4860::8844",
    "1.1.1.1": "2606:4700:4700::1111",
    "1.0.0.1": "2606:4700:4700::1001",
    "208.67.222.222": "2620:119:35::35",
    "208.67.220.220": "2620:119:53::53",
    "9.9.9.9": "2620:fe::fe",
    "149.112.112.112": "2620:fe::9",
    "94.140.14.14": "2a10:50c0::ad1:ff",
    "94.140.15.15": "2a10:50c0::ad2:ff",
    "45.90.28.0": "2a07:a8c0::",
    "45.90.30.0": "2a07:a8c1::",
}

# --------------------------------------------------------------------
# Validazione

def validate_ip(ip: str, allow_empty: bool = False) -> bool:
    if not ip:
        return allow_empty
    try:
        address = ipaddress.IPv4Address(ip.strip())
    except ValueError:
        return False
    # 0.x.x.x, multicast, broadcast e indirizzi riservati non possono essere server DNS
    return not (address.packed[0] == 0 or address.is_multicast or address.is_reserved)


def validate_servers(primary: str, secondary: str = "") -> str | None:
    """Restituisce il messaggio d'errore da mostrare, oppure None se è tutto valido."""
    if not validate_ip(primary):
        return "DNS primario non valido."
    if not validate_ip(secondary, allow_empty=True):
        return "DNS secondario non valido."
    if primary.strip() == secondary.strip():
        return "Il DNS secondario deve essere diverso dal primario."
    return None

# --------------------------------------------------------------------
# Lettura DNS corrente

def get_current_dns() -> dict:
    """Restituisce {"primary": str, "secondary": str, "source": str}"""
    try:
        if OS == "Windows":
            return _current_windows()
        elif OS == "Linux":
            return _current_linux()
        elif OS == "Darwin":
            return _current_macos()
    except Exception as e:
        return _dns_info([], f"Errore: {e}")
    return _dns_info([], "OS non supportato")


def _dns_info(servers: list, source: str) -> dict:
    return {
        "primary": servers[0] if servers else EMPTY,
        "secondary": servers[1] if len(servers) > 1 else EMPTY,
        "source": source,
    }


def _current_windows() -> dict:
    adapters = _win_adapters()
    if not adapters:
        return _dns_info([], "nessuna connessione di rete attiva")
    # Se una scheda non ha DNS IPv4 si passa alla successiva
    adapter = next((a for a in adapters if a.dns4), adapters[0])
    return _dns_info(adapter.dns4, f'scheda di rete "{adapter.name}"')


def _current_linux() -> dict:
    try:
        servers = _read_nameservers(RESOLV_CONF)
        source = RESOLV_CONF
        if servers == [RESOLVED_STUB] and os.path.exists(RESOLVED_UPSTREAM):
            servers = _read_nameservers(RESOLVED_UPSTREAM)
            source = "systemd-resolved"
        return _dns_info(servers, source)
    except FileNotFoundError:
        return _dns_info([], f"{RESOLV_CONF} non trovato")


def _read_nameservers(path: str) -> list:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        rows = [line.split() for line in f]
    return [r[1] for r in rows if len(r) >= 2 and r[0] == "nameserver"]


def _current_macos() -> dict:
    source = "networksetup -getdnsservers"
    for svc in _mac_services():
        _ok, out = _run(["networksetup", "-getdnsservers", svc])
        servers = [line.strip() for line in out.splitlines() if validate_ip(line.strip())]
        if servers:
            return _dns_info(servers, source)
    return _dns_info([], source)

# --------------------------------------------------------------------
# Applicazione DNS

def apply_dns(primary: str, secondary: str = "") -> list:
    """Applica i DNS al sistema.

    Restituisce gli avvisi da mostrare all'utente (lista vuota se è andato tutto bene).
    Solleva PermissionError se mancano i privilegi, RuntimeError se non è stato applicato nulla.
    """
    primary, secondary = primary.strip(), (secondary or "").strip()
    if secondary == primary:
        secondary = ""
    error = validate_servers(primary, secondary)
    if error:
        raise RuntimeError(error)
    servers = [primary] + ([secondary] if secondary else [])

    if OS == "Windows":
        return _apply_windows(servers)
    elif OS == "Linux":
        return _apply_linux(servers)
    elif OS == "Darwin":
        return _set_macos(servers)
    raise RuntimeError(f"Sistema non supportato: {OS}")


def restore_default() -> list:
    """Torna ai DNS automatici. Stesse regole di apply_dns per avvisi ed eccezioni."""
    if OS == "Windows":
        return _restore_windows()
    elif OS == "Linux":
        return _restore_linux()
    elif OS == "Darwin":
        return _set_macos(["empty"])
    raise RuntimeError(f"Sistema non supportato: {OS}")


def _ipv6_equivalents(servers: list) -> list:
    # Se il primario non ha un equivalente noto non si imposta nulla: usare solo quello
    # del secondario darebbe la precedenza al server sbagliato.
    if servers[0] not in IPV6_EQUIVALENTS:
        return []
    return [IPV6_EQUIVALENTS[s] for s in servers if s in IPV6_EQUIVALENTS]

# --------------------------------------------------------------------
# Helpers comuni

def _run(args: list, timeout: int = 15) -> tuple:
    """Esegue un comando senza aprire finestre. Restituisce (riuscito, output)."""
    try:
        r = subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            # nmcli traduce le risposte: servono in inglese per poterle interpretare
            env={**os.environ, "LC_ALL": "C"} if OS == "Linux" else None,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return False, "tempo scaduto"
    except OSError as e:
        return False, str(e)
    return r.returncode == 0, _decode(r.stdout).strip()


def _decode(data: bytes) -> str:
    # netsh usa la codifica della console, che su Windows può essere UTF-8 oppure OEM
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("oem" if OS == "Windows" else "utf-8", errors="replace")


def _outcome(targets: list, failures: list, warnings: list) -> list:
    """Errore se è fallito tutto, altrimenti gli avvisi (compresi i fallimenti parziali)."""
    if len(failures) == len(targets):
        raise RuntimeError("Operazione non riuscita.\n\n" + "\n".join(failures))
    return [f"Non riuscito su {f}" for f in failures] + warnings

# --------------------------------------------------------------------
# Windows

def _win_adapters() -> list:
    from dns.win_adapters import internet_adapters

    return internet_adapters()


def _win_targets() -> list:
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError(PERMISSION_MESSAGE)
    adapters = _win_adapters()
    if not adapters:
        raise RuntimeError("Nessuna connessione di rete attiva.")
    return adapters


def _netsh(family: str, *args: str) -> tuple:
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "netsh.exe")
    return _run([exe, "interface", family, *args])


def _netsh_set(family: str, index: int, servers: list) -> tuple:
    """Imposta i server su una scheda. Restituisce (primario ok, secondario ok, output)."""
    # Le schede si indicano per indice: i nomi possono contenere accenti o simboli.
    # validate=no: altrimenti netsh interroga il server, rallenta e può segnalare falsi errori.
    ok, out = _netsh(
        family, "set", "dnsservers", f"name={index}", "source=static",
        f"address={servers[0]}", "validate=no",
    )
    if not ok or len(servers) < 2:
        return ok, True, out
    ok2, out = _netsh(
        family, "add", "dnsservers", f"name={index}",
        f"address={servers[1]}", "index=2", "validate=no",
    )
    return True, ok2, out


def _netsh_dhcp(family: str, index: int) -> tuple:
    return _netsh(family, "set", "dnsservers", f"name={index}", "source=dhcp")


def _apply_windows(servers: list) -> list:
    adapters = _win_targets()
    servers6 = _ipv6_equivalents(servers)
    failures, warnings = [], []
    router_ipv6 = []

    for a in adapters:
        ok, ok2, out = _netsh_set("ipv4", a.index, servers)
        if not ok:
            failures.append(f'"{a.name}": {out}')
            continue
        if not ok2:
            warnings.append(f'DNS secondario non impostato su "{a.name}": {out}')

        if not a.ipv6_index or not a.dns6:
            continue
        if servers6:
            ok, ok2, out = _netsh_set("ipv6", a.ipv6_index, servers6)
            if not (ok and ok2):
                warnings.append(f'DNS IPv6 non impostato su "{a.name}": {out}')
        else:
            # Toglie l'IPv6 di un provider applicato in precedenza da questa app
            if set(a.dns6) & set(IPV6_EQUIVALENTS.values()):
                _netsh_dhcp("ipv6", a.ipv6_index)
            router_ipv6.append(f'"{a.name}"')

    result = _outcome(adapters, failures, warnings)
    if router_ipv6:
        result.append(
            f"La rete fornisce anche un DNS IPv6 su {', '.join(router_ipv6)}: il sistema "
            "potrebbe usarlo al posto di quello scelto, che non ha un equivalente IPv6 noto."
        )
    return result


def _restore_windows() -> list:
    adapters = _win_targets()
    failures, warnings = [], []
    for a in adapters:
        ok, out = _netsh_dhcp("ipv4", a.index)
        if not ok:
            failures.append(f'"{a.name}": {out}')
            continue
        if a.ipv6_index:
            ok, out = _netsh_dhcp("ipv6", a.ipv6_index)
            if not ok:
                warnings.append(f'DNS IPv6 non ripristinato su "{a.name}": {out}')
    return _outcome(adapters, failures, warnings)

# --------------------------------------------------------------------
# Linux
#
# /etc/resolv.conf di solito è gestito da NetworkManager o systemd-resolved, che lo
# riscrivono: si passa da loro quando ci sono, e si tocca il file solo in loro assenza.

def _linux_manager() -> str:
    if shutil.which("nmcli"):
        ok, out = _run(["nmcli", "-t", "-f", "RUNNING", "general"])
        if ok and out == "running" and _nm_connections():
            return "networkmanager"
    if shutil.which("resolvectl") and "/systemd/resolve/" in os.path.realpath(RESOLV_CONF):
        if _default_interfaces():
            return "resolved"
    return "file"


def _require_root():
    if os.geteuid() != 0:
        raise PermissionError(PERMISSION_MESSAGE)


def _default_interfaces() -> list:
    """Interfacce con una rotta predefinita IPv4."""
    try:
        with open(PROC_ROUTE, "r", encoding="ascii") as f:
            rows = [line.split() for line in f.readlines()[1:]]
    except OSError:
        return []
    return list(dict.fromkeys(r[0] for r in rows if len(r) > 1 and r[1] == "00000000"))


def _nm_connections() -> list:
    """Connessioni [(uuid, interfaccia)] attive che portano a Internet, VPN escluse."""
    ok, out = _run(["nmcli", "-t", "-f", "UUID,TYPE,DEVICE", "connection", "show", "--active"])
    if not ok:
        return []
    rows = [line.split(":", 2) for line in out.splitlines()]
    default = _default_interfaces()
    return [
        (r[0], r[2])
        for r in rows
        if len(r) == 3 and r[2] in default and r[1] not in ("vpn", "wireguard", "tun")
    ]


def _apply_linux(servers: list) -> list:
    _require_root()
    manager = _linux_manager()
    if manager == "networkmanager":
        return _set_networkmanager(servers, _ipv6_equivalents(servers), ignore_auto=True)
    if manager == "resolved":
        return _set_resolved(servers + _ipv6_equivalents(servers))
    _apply_resolv_conf(servers)
    return []


def _restore_linux() -> list:
    _require_root()
    manager = _linux_manager()
    if manager == "networkmanager":
        return _set_networkmanager([], [], ignore_auto=False)
    if manager == "resolved":
        return _set_resolved([])
    _restore_resolv_conf()
    return []


def _set_networkmanager(servers: list, servers6: list, ignore_auto: bool) -> list:
    flag = "yes" if ignore_auto else "no"
    connections = _nm_connections()
    failures, warnings = [], []
    for uuid, device in connections:
        ok, out = _run([
            "nmcli", "connection", "modify", uuid,
            "ipv4.dns", " ".join(servers), "ipv4.ignore-auto-dns", flag,
            "ipv6.dns", " ".join(servers6), "ipv6.ignore-auto-dns", flag,
        ])
        if not ok:
            failures.append(f'"{device}": {out}')
            continue
        ok, out = _run(["nmcli", "device", "reapply", device])
        if not ok:
            warnings.append(f'Riconnetti "{device}" per rendere attiva la modifica: {out}')
    return _outcome(connections, failures, warnings)


def _set_resolved(servers: list) -> list:
    interfaces = _default_interfaces()
    failures = []
    for iface in interfaces:
        args = ["dns", iface, *servers] if servers else ["revert", iface]
        ok, out = _run(["resolvectl", *args])
        if not ok:
            failures.append(f'"{iface}": {out}')
    warnings = _outcome(interfaces, failures, [])
    if servers:
        warnings.append("Con systemd-resolved la modifica vale fino al riavvio o alla riconnessione.")
    return warnings


def _read_resolv_conf() -> str:
    try:
        with open(RESOLV_CONF, "r", encoding="utf-8", errors="surrogateescape") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _write_file(path: str, content: str):
    with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(content)


def _apply_resolv_conf(servers: list):
    current = _read_resolv_conf()
    # Senza il marcatore il file è quello originale del sistema: va salvato per il ripristino
    if RESOLV_MARKER not in current:
        _write_file(RESOLV_BACKUP, current)
    kept = [
        line
        for line in current.splitlines()
        if line.split()[:1] != ["nameserver"] and line.strip() != RESOLV_MARKER
    ]
    lines = [RESOLV_MARKER, *kept, *(f"nameserver {s}" for s in servers)]
    _write_file(RESOLV_CONF, "\n".join(lines) + "\n")


def _restore_resolv_conf():
    if RESOLV_MARKER not in _read_resolv_conf():
        return  # il file è già quello del sistema
    try:
        with open(RESOLV_BACKUP, "r", encoding="utf-8", errors="surrogateescape") as f:
            original = f.read()
    except FileNotFoundError:
        raise RuntimeError(
            f"Copia originale di {RESOLV_CONF} non trovata: il file non è stato modificato "
            "per non lasciare il sistema senza DNS."
        ) from None
    _write_file(RESOLV_CONF, original)
    os.remove(RESOLV_BACKUP)

# --------------------------------------------------------------------
# macOS

def _mac_services() -> list:
    _ok, out = _run(["networksetup", "-listallnetworkservices"])
    return [
        line.strip()
        for line in out.splitlines()[1:]
        if line.strip() and not line.startswith("*")
    ]


def _set_macos(servers: list) -> list:
    """Imposta i server su tutti i servizi di rete ("empty" = automatici)."""
    services = _mac_services()
    if not services:
        raise RuntimeError("Nessun servizio di rete trovato.")
    failures = []
    for svc in services:
        ok, out = _run(["networksetup", "-setdnsservers", svc, *servers])
        # networksetup può segnalare un errore solo nel testo
        if not ok or "** Error" in out:
            failures.append(f'"{svc}": {out}')
    if len(failures) == len(services) and os.geteuid() != 0:
        raise PermissionError(PERMISSION_MESSAGE)
    return _outcome(services, failures, [])
