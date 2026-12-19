from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from . import __version__
from .schedule import CronExpressionError, next_runs


def _parse_after(value: str) -> datetime:
    candidate = value.strip()
    if candidate.endswith("Z"):
        candidate = candidate[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use ISO 8601, for example 2026-12-19T17:00:00+01:00.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("Include an explicit UTC offset to avoid ambiguous local times.")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cron-preview",
        description="Preview upcoming run times for a five-field cron expression.",
        epilog="Example: cron-preview '30 9 * * MON-FRI' --tz Europe/Paris --count 5",
    )
    parser.add_argument("expression", help="Five cron fields, or @hourly/@daily/@weekly/@monthly/@yearly")
    parser.add_argument("--tz", default="UTC", help="IANA time zone used by the schedule (default: UTC)")
    parser.add_argument("--count", type=int, default=5, help="Number of occurrences to show (1-50; default: 5)")
    parser.add_argument("--after", type=_parse_after, help="Only show times after this ISO 8601 datetime with an explicit UTC offset")
    parser.add_argument("--max-years", type=int, default=8, help="Search horizon for infrequent schedules (1-20; default: 8)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    reference = args.after or datetime.now(timezone.utc)
    try:
        runs = next_runs(args.expression, args.tz, reference, args.count, args.max_years)
    except (CronExpressionError, ValueError) as exc:
        parser.error(str(exc))

    print(f"Expression: {args.expression}")
    print(f"Time zone:  {args.tz}")
    print(f"After:      {reference.isoformat()}")
    print("\nUpcoming runs:")
    for run in runs:
        utc = run.astimezone(timezone.utc)
        print(f"  {run.strftime('%a %d %b %Y %H:%M %Z')}  |  {utc.strftime('%Y-%m-%d %H:%M UTC')}")
    print("\nDST note: nonexistent local times are skipped; repeated fall-back times appear twice.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
