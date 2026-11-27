"""Run the complete validated path and emit the PDF/diagram."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--native-binary", type=Path)
    parser.add_argument("--data", type=Path, default=Path("data/official"))
    parser.add_argument(
        "--with-truncation",
        action="store_true",
        help="Añadir comparación 64/96/192/384 solo en desarrollo",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.output.resolve()
    data = args.data.resolve()
    run_id = datetime.now(UTC).strftime("r%Y%m%d_%H%M%S_%f")
    if not args.native_binary:
        subprocess.run(["docker", "compose", "up", "-d", "--wait", "qdrant"], cwd=root, check=True)
    command = [
        sys.executable,
        "-m",
        "aurum_market.official",
        "--data",
        str(data),
        "--run-id",
        run_id,
        "--output",
        str(out),
        "--restart",
    ]
    if args.native_binary:
        command.extend(["--native-binary", str(args.native_binary.resolve())])
    env = os.environ | {"PYTHONPATH": str(root / "src")}
    subprocess.run(command, cwd=root, env=env, check=True)
    if args.with_truncation:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "aurum_market.truncation",
                "--data",
                str(data),
                "--output",
                str(out / "truncation"),
            ],
            cwd=root,
            env=env,
            check=True,
        )
        shutil.copyfile(
            out / "truncation/comparacion_truncamiento.json", out / "comparacion_truncamiento.json"
        )
    subprocess.run(
        [sys.executable, "-m", "aurum_market.report_official", str(out)],
        cwd=root,
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()
