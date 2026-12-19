"""
Finds this computer's addresses on the local network, and checks if a port is free.

web_app.py shows the addresses (and a QR code) so other devices know what to open.
main.py checks the port before it starts the server.
"""

import socket

# Any public address works here: connecting a UDP socket sends no data,
# it only makes Windows choose the network card that leads to the network.
ADDRESS_FOR_FINDING_OWN_IP = ("8.8.8.8", 80)
PORT_CHECK_TIMEOUT_SECONDS = 0.5
# Addresses that only this computer can reach; other devices cannot use them.
LOOPBACK_PREFIX = "127."
# Windows gives these to a network card that found no network (no DHCP answer).
NO_NETWORK_PREFIX = "169.254."


def find_local_ip_addresses() -> list[str]:
    """The best address first: the one on the network card that leads to the internet."""
    found_addresses = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe_socket:
            probe_socket.connect(ADDRESS_FOR_FINDING_OWN_IP)
            found_addresses.append(probe_socket.getsockname()[0])
    except OSError:
        pass  # No route to the internet; the list below can still find the address.

    try:
        address_infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        address_infos = []
    for address_info in address_infos:
        address = address_info[4][0]
        is_usable = not address.startswith(LOOPBACK_PREFIX) and not address.startswith(NO_NETWORK_PREFIX)
        if is_usable and address not in found_addresses:
            found_addresses.append(address)
    return found_addresses


def is_port_in_use(port: int) -> bool:
    """
    True when a program already answers on this port (often LAN Share itself).
    We test by connecting, because on Windows the web server may share a busy
    port without an error (it sets the SO_REUSEADDR option).
    """
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=PORT_CHECK_TIMEOUT_SECONDS):
            return True
    except OSError:
        return False
