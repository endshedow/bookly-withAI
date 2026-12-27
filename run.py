"""Offline development launcher. Ctrl+C stops both processes."""

import os
import socket
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
deps = root / ".runtime"
if not (deps / ".ready").exists():
    with zipfile.ZipFile(root / "vendor/framework.zip") as archive:
        archive.extractall(deps)
    (deps / ".ready").touch()
os.environ["PYTHONPATH"] = os.pathsep.join(
    [str(deps), os.environ.get("PYTHONPATH", "")]
)


def manage(*args):
    return [sys.executable, "manage.py", *args]


if len(sys.argv) > 1:
    sys.exit(subprocess.call(manage(*sys.argv[1:])))
subprocess.run(manage("migrate", "--noinput"), check=True)
subprocess.run(manage("seed_demo"), check=True)
requested = os.getenv("LISTEN", "127.0.0.1:8000")
host, separator, raw_port = requested.rpartition(":")
if not separator:
    host, raw_port = "127.0.0.1", requested
try:
    port = int(raw_port)
except ValueError:
    raise SystemExit("LISTEN should look like 127.0.0.1:8000")


def available(candidate):
    with socket.socket() as probe:
        try:
            probe.bind((host.strip("[]"), candidate))
            return True
        except OSError:
            return False


original_port = port
while port < original_port + 100 and not available(port):
    port += 1
if port == original_port + 100:
    raise SystemExit(
        f"No free port found near {original_port}. "
        "Set LISTEN=127.0.0.1:8010 and retry."
    )

if port != original_port:
    print(f"Port {original_port} is busy. Litora will use {port} instead.", flush=True)
print(f"Open http://{host}:{port}/ in your browser.", flush=True)

worker = subprocess.Popen(manage("work"))
try:
    subprocess.run(
        manage("runserver", f"{host}:{port}", "--noreload"),
        check=True,
    )
except KeyboardInterrupt:
    pass
finally:
    worker.terminate()
    worker.wait()
