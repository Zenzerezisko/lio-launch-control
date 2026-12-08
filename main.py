"""Launch Control Room entry point: dashboard, sync, or one-shot analysis."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description="Lio Launch Control Room")
    parser.add_argument("command", choices=("serve", "analyze", "sync"), nargs="?", default="serve")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            import dashboard
            dashboard.run(args.host, args.port)
        elif args.command == "analyze":
            from risk_engine import analyze, REPORTS
            REPORTS.mkdir(exist_ok=True)
            output = REPORTS / "risk_report.json"
            output.write_text(json.dumps(analyze(), indent=2), encoding="utf-8")
            print(f"Risk report written to {output}")
        else:
            from sync_portal import sync_files
            sync_files()
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        raise SystemExit(f"Launch Control Room could not {args.command}: {exc}") from exc


if __name__ == "__main__":
    main()
