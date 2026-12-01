#!/usr/bin/env python3
"""Report filesystem usage and alert when the configured used-space limit is reached."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys


def usage(volume, threshold):
    if not 0 < threshold <= 100:
        raise ValueError("threshold_percent must be between 0 and 100")
    space = shutil.disk_usage(volume)
    percent = 100 * space.used / space.total
    return percent >= threshold, (
        f"{socket.gethostname()}: {volume} is {percent:.1f}% used (limit {threshold:g}%). "
        f"{space.free / 1024**3:.1f} GiB free of {space.total / 1024**3:.1f} GiB."
    )


def notification(body):
    subprocess.run([
        "/usr/bin/osascript", "-e",
        'on run argv\ndisplay notification (item 1 of argv) with title "Disk usage warning" sound name "Glass"\nend run',
        body,
    ], check=True, timeout=15)


def check(config, dry_run=False):
    exceeded, body = usage(config["volume"], float(config["threshold_percent"]))
    print(body, flush=True)
    if dry_run or not exceeded:
        return 0
    try:
        notification(body)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"macOS notification failed: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="print usage without sending alerts")
    args = parser.parse_args()
    raise SystemExit(check(json.loads(args.config.read_text()), args.check))
