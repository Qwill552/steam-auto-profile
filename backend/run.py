"""Локальный лаунчер Steam Auto Profile Studio."""

from __future__ import annotations

import os
import socket
import threading
import time
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8765


def _wait_and_open_browser(host: str, port: int) -> None:
    if os.environ.get("SAP_NO_BROWSER") == "1":
        return
    url = f"http://{host}:{port}"
    for _ in range(40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            if sock.connect_ex((host, port)) == 0:
                webbrowser.open(url)
                return
        time.sleep(0.2)


def main() -> None:
    threading.Thread(target=_wait_and_open_browser, args=(HOST, PORT), daemon=True).start()
    print(f"Steam Auto Profile Studio: http://{HOST}:{PORT}")
    uvicorn.run("backend.main:app", host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
