"""
Tests for the small helper files: app/device_names.py and app/network_addresses.py.
"""

import socket

import pytest

from device_names import UNKNOWN_DEVICE_NAME, describe_device
from network_addresses import find_local_ip_addresses, is_port_in_use


@pytest.mark.parametrize("user_agent, expected_name", [
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit", "iPhone"),
    ("Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X)", "iPad"),
    ("Mozilla/5.0 (Linux; Android 14; Pixel 8) Mobile", "Android"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130", "Windows PC"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) Safari", "Mac"),
    ("Mozilla/5.0 (X11; CrOS x86_64 14541.0.0)", "Chromebook"),
    ("Mozilla/5.0 (X11; Linux x86_64) Firefox/130", "Linux PC"),
    ("curl/8.0", UNKNOWN_DEVICE_NAME),
    ("", UNKNOWN_DEVICE_NAME),
])
def test_device_names(user_agent, expected_name):
    assert describe_device(user_agent) == expected_name


def test_busy_port_is_found():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listening_socket:
        # Port 0 asks Windows for any free port.
        listening_socket.bind(("127.0.0.1", 0))
        listening_socket.listen()
        busy_port = listening_socket.getsockname()[1]
        assert is_port_in_use(busy_port) is True


def test_free_port_is_found():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe_socket:
        probe_socket.bind(("127.0.0.1", 0))
        free_port = probe_socket.getsockname()[1]
    # The socket is closed now, so nothing answers on that port.
    assert is_port_in_use(free_port) is False


def test_local_addresses_skip_unusable_ones():
    for address in find_local_ip_addresses():
        assert not address.startswith("127.")
        assert not address.startswith("169.254.")
        assert len(address.split(".")) == 4
