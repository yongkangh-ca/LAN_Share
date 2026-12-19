"""
Runs the web server (waitress) in a background thread.

main.py starts it before it opens the desktop window, and stops it when the
window closes. The server listens on all network cards, so other devices on
the same network can reach it.
"""

import threading

from waitress.server import create_server

# Listen on all network cards, not only on this computer ("127.0.0.1").
LISTEN_ON_ALL_NETWORKS = "0.0.0.0"
# Several devices can upload and download at the same time.
SERVER_THREAD_COUNT = 8


class BackgroundServer:
    def __init__(self, app, port: int, max_request_size_in_bytes: int):
        # create_server opens the port at once, so a busy port fails here, before the window opens.
        self.server = create_server(
            app,
            host=LISTEN_ON_ALL_NETWORKS,
            port=port,
            threads=SERVER_THREAD_COUNT,
            # waitress has its own size limit (1 GB by default); keep it the same as Flask's.
            max_request_body_size=max_request_size_in_bytes,
        )
        # "daemon" threads do not keep the program alive after the window closes.
        self.thread = threading.Thread(target=self.server.run, name="web-server", daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.server.close()
