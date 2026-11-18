"""Start and stop a disposable loopback server for verification scripts."""

from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx

from app.database import ROOT


def loopback_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return str(listener.getsockname()[1])


def stop_server(process):
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        # A Windows venv executable can be a launcher with a separate Python
        # child. Stopping only the launcher leaves the child holding SQLite open.
        taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        subprocess.run(
            [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
            check=True, stdout=subprocess.DEVNULL, timeout=10,
        )
    else:
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


@contextmanager
def running_server(env):
    process = subprocess.Popen(
        [sys.executable, "-m", "scripts.local", "start"],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
    )
    try:
        address = f"http://127.0.0.1:{env['PORT']}"
        with httpx.Client(base_url=address, timeout=1, trust_env=False) as client:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Documented startup command exited.")
                try:
                    if client.get("/healthz").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Documented startup did not become ready.")
        yield address
    finally:
        stop_server(process)
