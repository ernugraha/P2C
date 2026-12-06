"""Find the addresses the phone can use to reach this computer."""

from __future__ import annotations

import socket


def local_ips() -> list[str]:
    """LAN IPv4 addresses of this machine, most likely one first."""
    found: list[str] = []

    # UDP "connect" sends no packets; it just asks the OS which interface it
    # would use, which is almost always the Wi-Fi/Ethernet one.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            found.append(s.getsockname()[0])
    except OSError:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass

    result: list[str] = []
    for ip in found:
        if ip.startswith(("127.", "169.254.")) or ip in result:
            continue
        result.append(ip)
    return result or ["127.0.0.1"]


def make_url(ip: str, port: int, token: str | None) -> str:
    url = f"http://{ip}:{port}/"
    if token:
        url += f"?token={token}"
    return url
