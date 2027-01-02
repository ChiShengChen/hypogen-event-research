"""Prepare reversed comparisons or select safely from saved JSON judge votes."""
import argparse
import json
from pathlib import Path
from . import native_fallback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "prepare", "select"))
    parser.add_argument("input", type=Path, help="JSON input; the caller manages model calls and saves outputs")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if args.action == "start":
        result = native_fallback.start(data["event_packet"], data["native"], data.get("challenger"))
    elif args.action == "prepare":
        result = native_fallback.prepare(data["event_packet"], data["native"], data["challenger"])
    else:
        result = native_fallback.select(data["prepared"], data["votes"])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
