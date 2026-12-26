#!/usr/bin/env python3
"""Sample macOS available-memory estimate for a Pi/Bonsai run."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Any


STOP = threading.Event()


def request_stop(_signum: int, _frame: Any) -> None:
    STOP.set()


def command_output(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, timeout=3, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{command[0]} exited {result.returncode}")
    return result.stdout


def sample(*, include_pressure: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "metric": "vm_stat free + inactive + speculative pages",
    }
    try:
        vm_stat = command_output(["/usr/bin/vm_stat"])
        page_size_match = re.search(r"page size of (\d+) bytes", vm_stat)
        if not page_size_match:
            raise RuntimeError("vm_stat page size was not found")
        page_size = int(page_size_match.group(1))
        pages: dict[str, int] = {}
        for key in ("free", "inactive", "speculative"):
            match = re.search(rf"^Pages {key}:\s+(\d+)\.", vm_stat, re.MULTILINE)
            if not match:
                raise RuntimeError(f"vm_stat Pages {key} was not found")
            pages[key] = int(match.group(1))
        result["page_size_bytes"] = page_size
        result["available_pages"] = sum(pages.values())
        result["available_bytes_estimate"] = result["available_pages"] * page_size
        result["vm_stat_pages"] = pages
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
        result["available_error"] = str(exc)

    if include_pressure:
        try:
            pressure = command_output(["/usr/bin/memory_pressure", "-Q"])
            total = re.search(r"system has (\d+)", pressure, re.IGNORECASE)
            percentage = re.search(r"memory free percentage:\s*(\d+)%", pressure, re.IGNORECASE)
            if total:
                result["physical_memory_bytes_reported"] = int(total.group(1))
            if percentage:
                result["memory_pressure_free_percent_reported"] = int(percentage.group(1))
        except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as exc:
            result["memory_pressure_error"] = str(exc)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ready-file", required=True, type=Path)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be positive")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    args.ready_file.unlink(missing_ok=True)
    index = 0
    with args.output.open("a", encoding="utf-8") as stream:
        while True:
            row = sample(include_pressure=index == 0)
            row["sample_index"] = index
            row["sample_kind"] = "initial" if index == 0 else "periodic"
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            if index == 0:
                args.ready_file.touch()
            index += 1
            if STOP.wait(args.interval):
                row = sample(include_pressure=True)
                row["sample_index"] = index
                row["sample_kind"] = "final"
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                stream.flush()
                break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
