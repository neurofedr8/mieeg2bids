"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .convert import convert, format_plan, run_validator
from .planner import make_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mieeg2bids", description="Convert raw EEG/MEG/iEEG recordings to BIDS."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    conv = sub.add_parser("convert", help="convert a source directory to a BIDS dataset")
    conv.add_argument("source", type=Path, help="source directory with raw recordings")
    conv.add_argument("output", type=Path, help="BIDS dataset directory to write")
    conv.add_argument("-c", "--config", type=Path, required=True, help="YAML mapping config")
    conv.add_argument("--dry-run", action="store_true",
                      help="print the planned source -> BIDS paths and write nothing")
    conv.add_argument("--overwrite", action="store_true", help="replace existing BIDS outputs")
    conv.add_argument("--validate", action="store_true", help="run the BIDS validator afterwards")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not args.source.is_dir():
        print(f"error: source directory not found: {args.source}", file=sys.stderr)
        return 2

    items = make_plan(args.source, config)
    if args.dry_run:
        print(format_plan(items))
        return 0

    report = convert(items, config, args.output, overwrite=args.overwrite)
    if args.validate:
        report.validation = run_validator(args.output)
    print(report.render())
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
