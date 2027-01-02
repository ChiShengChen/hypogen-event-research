"""Only run or preflight --probe-native may call a native provider."""
import argparse
import json

from . import harness


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("preflight", "run", "summarize"):
        selected = sub.add_parser(command)
        selected.add_argument("--output", default=str(harness.DEFAULT_OUTPUT))
        if command == "summarize":
            selected.add_argument("--audits")
        else:
            selected.add_argument("--manifest")
        if command == "preflight":
            selected.add_argument("--probe-native", action="store_true", help="Make one tiny native runtime call; never counts as a case.")
    args = parser.parse_args(argv)
    try:
        if args.command == "summarize":
            result = harness.summarize(output=args.output, audits=args.audits)
        elif args.command == "preflight":
            result = harness.preflight(args.manifest, output=args.output, probe_native=args.probe_native)
        else:
            result = getattr(harness, args.command)(args.manifest, output=args.output)
    except harness.AuditInputError as exc:
        result = {"status": "blocked_input", "reason": str(exc), "gate": None}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result["status"].startswith("blocked") else 0


if __name__ == "__main__":
    raise SystemExit(main())
