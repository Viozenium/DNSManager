import copy
import json
import os
import platform
import shutil
import sys


def _config_dir() -> str:
    system = platform.system()
    if system == "Windows":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif system == "Darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(base, "DNSManager")
    os.makedirs(path, exist_ok=True)
    return path


CONFIG_FILE = os.path.join(_config_dir(), "config.json")

DEFAULT_DNS_LIST = [
    {"name": "Google", "primary": "8.8.8.8", "secondary": "8.8.4.4"},
    {"name": "Cloudflare", "primary": "1.1.1.1", "secondary": "1.0.0.1"},
    {"name": "OpenDNS", "primary": "208.67.222.222", "secondary": "208.67.220.220"},
    {"name": "Quad9", "primary": "9.9.9.9", "secondary": "149.112.112.112"},
    {"name": "AdGuard", "primary": "94.140.14.14", "secondary": "94.140.15.15"},
    {"name": "NextDNS", "primary": "45.90.28.0", "secondary": "45.90.30.0"},
    {"name": "Comodo Secure", "primary": "8.26.56.26", "secondary": "8.20.247.20"},
]

DEFAULT_CONFIG = {
    "theme": "dark",
    "dns_list": DEFAULT_DNS_LIST,
}


def _legacy_config_files() -> list:
    """Posizioni usate fino alla v1.0.3: cartella di avvio e cartella dell'app."""
    if getattr(sys, "frozen", False):
        app_dir = os.path.dirname(sys.executable)
    else:
        app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [os.path.join(app_dir, "config.json"), os.path.join(os.getcwd(), "config.json")]


def _read_json(path: str):
    # utf-8-sig accetta anche i file salvati con BOM (es. dal Blocco note)
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def _clean_entry(entry) -> dict | None:
    """Normalizza una voce della lista DNS; None se è inutilizzabile."""
    if not isinstance(entry, dict) or not entry.get("name") or not entry.get("primary"):
        return None
    return {key: str(entry.get(key) or "") for key in ("name", "primary", "secondary")}


def _sanitize(raw) -> tuple:
    """Restituisce (config utilizzabile, True se qualcosa è stato scartato)."""
    data = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return data, True
    damaged = False
    if "theme" in raw:
        if isinstance(raw["theme"], str):
            data["theme"] = raw["theme"]
        else:
            damaged = True
    if "dns_list" in raw:
        if isinstance(raw["dns_list"], list):
            entries = [_clean_entry(e) for e in raw["dns_list"]]
            data["dns_list"] = [e for e in entries if e]
            damaged = damaged or None in entries
        else:
            damaged = True
    return data, damaged


class ConfigManager:
    def __init__(self):
        is_new = not os.path.exists(CONFIG_FILE)
        self._data = self._load_legacy() if is_new else self._load()
        if is_new:
            try:
                self.save()
            except OSError:
                pass  # l'app resta utilizzabile anche se la cartella non è scrivibile

    # --------------------------------------------------------------------
    # I/O

    def _load(self) -> dict:
        try:
            data, damaged = _sanitize(_read_json(CONFIG_FILE))
        except (OSError, ValueError):
            data, damaged = copy.deepcopy(DEFAULT_CONFIG), True
        if damaged:
            try:
                shutil.copy(CONFIG_FILE, CONFIG_FILE + ".corrotto")
            except OSError:
                pass
        return data

    def _load_legacy(self) -> dict:
        for path in _legacy_config_files():
            try:
                raw = _read_json(path)
            except (OSError, ValueError):
                continue
            # Nella cartella di avvio può esserci il config.json di un altro programma
            if isinstance(raw, dict) and isinstance(raw.get("dns_list"), list):
                return _sanitize(raw)[0]
        return copy.deepcopy(DEFAULT_CONFIG)

    def save(self):
        self._write(self._data)

    def _write(self, data: dict):
        # Scrittura in due passi: un'interruzione non può lasciare il file a metà
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)

    # --------------------------------------------------------------------
    # Tema

    @property
    def theme(self) -> str:
        return self._data["theme"]

    @theme.setter
    def theme(self, value: str):
        self._data["theme"] = value

    # --------------------------------------------------------------------
    # Lista DNS

    @property
    def dns_list(self) -> list:
        return self._data["dns_list"]

    def _set_dns_list(self, entries: list):
        # Prima il file: se il salvataggio fallisce la lista in memoria resta invariata
        data = {**self._data, "dns_list": entries}
        self._write(data)
        self._data = data

    def add_dns(self, entry: dict):
        self._set_dns_list([*self.dns_list, entry])

    def update_dns(self, idx: int, entry: dict):
        entries = list(self.dns_list)
        entries[idx] = entry
        self._set_dns_list(entries)

    def remove_dns(self, idx: int):
        entries = list(self.dns_list)
        del entries[idx]
        self._set_dns_list(entries)

    def reset_dns_list(self):
        self._set_dns_list(copy.deepcopy(DEFAULT_DNS_LIST))
