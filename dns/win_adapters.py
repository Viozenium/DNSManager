"""Lettura delle schede di rete Windows tramite API native (iphlpapi).

Evita di avviare PowerShell/netsh solo per leggere: è immediato, non apre finestre
e non dipende dalla lingua del sistema o dalla codifica della console.
"""

import ctypes
import ipaddress
from ctypes import (
    POINTER,
    Structure,
    c_byte,
    c_char_p,
    c_int,
    c_ubyte,
    c_uint32,
    c_uint64,
    c_void_p,
    c_wchar_p,
)
from dataclasses import dataclass, field

_AF_INET = 2
_AF_INET6 = 23
_IF_UP = 1
_ERROR_BUFFER_OVERFLOW = 111
_ERROR_NO_DATA = 232
# skip anycast | skip multicast | include gateways
_FLAGS = 0x2 | 0x4 | 0x80

# Loopback, PPP, "proprietary virtual" (Wintun/WireGuard) e tunnel: non sono schede
# della rete locale, e cambiarne il DNS romperebbe le VPN.
_EXCLUDED_IF_TYPES = {24, 23, 53, 131}

# Segnaposto che Windows assegna alle schede senza un vero DNS IPv6.
_IPV6_PLACEHOLDERS = ipaddress.IPv6Network("fec0::/10")


class _SocketAddress(Structure):
    _fields_ = [("sockaddr", c_void_p), ("length", c_int)]


class _AddressNode(Structure):
    pass


_AddressNode._fields_ = [
    ("Length", c_uint32),
    ("Reserved", c_uint32),
    ("Next", POINTER(_AddressNode)),
    ("Address", _SocketAddress),
]


class _AdapterNode(Structure):
    pass


_AdapterNode._fields_ = [
    ("Length", c_uint32),
    ("IfIndex", c_uint32),
    ("Next", POINTER(_AdapterNode)),
    ("AdapterName", c_char_p),
    ("FirstUnicastAddress", c_void_p),
    ("FirstAnycastAddress", c_void_p),
    ("FirstMulticastAddress", c_void_p),
    ("FirstDnsServerAddress", POINTER(_AddressNode)),
    ("DnsSuffix", c_wchar_p),
    ("Description", c_wchar_p),
    ("FriendlyName", c_wchar_p),
    ("PhysicalAddress", c_ubyte * 8),
    ("PhysicalAddressLength", c_uint32),
    ("Flags", c_uint32),
    ("Mtu", c_uint32),
    ("IfType", c_uint32),
    ("OperStatus", c_int),
    ("Ipv6IfIndex", c_uint32),
    ("ZoneIndices", c_uint32 * 16),
    ("FirstPrefix", c_void_p),
    ("TransmitLinkSpeed", c_uint64),
    ("ReceiveLinkSpeed", c_uint64),
    ("FirstWinsServerAddress", c_void_p),
    ("FirstGatewayAddress", POINTER(_AddressNode)),
    ("Ipv4Metric", c_uint32),
    ("Ipv6Metric", c_uint32),
]


@dataclass
class Adapter:
    name: str
    index: int
    ipv6_index: int
    if_type: int
    is_up: bool
    metric: int
    dns4: list = field(default_factory=list)
    dns6: list = field(default_factory=list)
    gateways: list = field(default_factory=list)


def _addresses(node) -> list:
    result = []
    while node:
        item = node.contents
        ptr = item.Address.sockaddr
        if ptr:
            family = int.from_bytes(ctypes.string_at(ptr, 2), "little")
            if family == _AF_INET:
                result.append(ipaddress.IPv4Address(ctypes.string_at(ptr + 4, 4)))
            elif family == _AF_INET6:
                result.append(ipaddress.IPv6Address(ctypes.string_at(ptr + 8, 16)))
        node = item.Next
    return result


def list_adapters() -> list:
    get_addresses = ctypes.WinDLL("iphlpapi").GetAdaptersAddresses
    get_addresses.argtypes = [c_uint32, c_uint32, c_void_p, c_void_p, POINTER(c_uint32)]
    get_addresses.restype = c_uint32

    size = c_uint32(32 * 1024)
    for _ in range(5):
        buffer = (c_byte * size.value)()
        code = get_addresses(0, _FLAGS, None, buffer, ctypes.byref(size))
        if code != _ERROR_BUFFER_OVERFLOW:
            break
    if code == _ERROR_NO_DATA:
        return []
    if code:
        raise OSError(f"Lettura delle schede di rete non riuscita (codice {code}).")

    adapters = []
    node = ctypes.cast(buffer, POINTER(_AdapterNode))
    while node:
        a = node.contents
        dns = _addresses(a.FirstDnsServerAddress)
        adapters.append(
            Adapter(
                name=a.FriendlyName or "",
                index=a.IfIndex,
                ipv6_index=a.Ipv6IfIndex,
                if_type=a.IfType,
                is_up=a.OperStatus == _IF_UP,
                metric=a.Ipv4Metric,
                dns4=[str(ip) for ip in dns if ip.version == 4],
                dns6=[str(ip) for ip in dns if ip.version == 6 and ip not in _IPV6_PLACEHOLDERS],
                gateways=[str(ip) for ip in _addresses(a.FirstGatewayAddress)],
            )
        )
        node = a.Next
    return adapters


def internet_adapters() -> list:
    """Schede attive che portano davvero a Internet (hanno un gateway), VPN escluse."""
    found = [
        a
        for a in list_adapters()
        if a.is_up and a.gateways and a.if_type not in _EXCLUDED_IF_TYPES
    ]
    return sorted(found, key=lambda a: a.metric)
