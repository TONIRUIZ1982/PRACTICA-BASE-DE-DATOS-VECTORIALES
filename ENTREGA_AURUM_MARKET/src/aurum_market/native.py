"""Optional dedicated Qdrant binary for isolated local runs without Docker."""

from __future__ import annotations

import os
import subprocess
import time
from urllib.parse import urlsplit
from urllib.request import urlopen


class NativeQdrant:
    def __init__(self, binary, url, directory):
        parsed = urlsplit(url)
        if parsed.hostname not in {"localhost", "127.0.0.1"} or not parsed.port:
            raise ValueError("El motor local requiere loopback y puerto explícito")
        self.binary = binary.resolve(strict=True)
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.url = url.rstrip("/")
        self.environment = {
            **os.environ,
            "QDRANT__SERVICE__HOST": "127.0.0.1",
            "QDRANT__SERVICE__HTTP_PORT": str(parsed.port),
            "QDRANT__SERVICE__GRPC_PORT": str(parsed.port + 1),
            "QDRANT__STORAGE__STORAGE_PATH": str(self.directory / "storage"),
            "QDRANT__STORAGE__SNAPSHOTS_PATH": str(self.directory / "snapshots"),
            "QDRANT__TELEMETRY_DISABLED": "true",
        }
        self.process = None

    def __enter__(self):
        with (self.directory / "qdrant.log").open("ab") as stream:
            self.process = subprocess.Popen(
                [self.binary],
                cwd=self.directory,
                env=self.environment,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and self.process.poll() is None:
                try:
                    with urlopen(self.url + "/readyz", timeout=1) as response:
                        if response.status == 200 and self.process.poll() is None:
                            return self
                except OSError:
                    time.sleep(0.2)
            raise RuntimeError(f"El motor no se inició: {self.directory / 'qdrant.log'}")
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)

    def restart(self):
        self.__exit__()
        self.__enter__()
