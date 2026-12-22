"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import DATATYPES, Config, ConfigError, load_config
from .convert import convert, format_plan, run_validator
from .datatype import IEEG_CHOICES
from .planner import make_plan


def _positive_int(value: str) -> int:
    if not value.isdigit() or int(value) == 0:
        raise argparse.ArgumentTypeError(f"must be a positive number of days, got {value!r}")
    return int(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mieeg2bids", description="Convert raw EEG/MEG/iEEG recordings to BIDS."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    conv = sub.add_parser("convert", help="convert a source directory to a BIDS dataset")
    conv.add_argument("source", type=Path, help="source directory with raw recordings")
    conv.add_argument("output", type=Path, help="BIDS dataset directory to write")
    conv.add_argument(
        "--regex",
        help="regex searched in each recording's path relative to SOURCE; selects the files and "
        "maps its named groups (subject, task, optional session, run) to BIDS entities. "
        "Without --regex and --config, sub-/ses-/task-/run- tokens in filenames are used",
    )
    conv.add_argument(
        "--datatype", choices=DATATYPES,
        help="BIDS datatype for every recording (default: inferred from the channel types)",
    )
    conv.add_argument(
        "--ieeg-type", choices=IEEG_CHOICES,
        help="with --datatype ieeg: what the channels typed 'eeg' really are",
    )
    conv.add_argument(
        "-c", "--config", type=Path,
        help="optional YAML config for participants, event names, several rules, reader "
        "options and dataset metadata; --regex replaces its rules",
    )
    conv.add_argument(
        "--anonymize", type=_positive_int, metavar="DAYSBACK",
        help="anonymize with MNE-BIDS, shifting recording dates back by DAYSBACK days; use the "
        "same secret value for the whole dataset, large enough to give dates before 1925",
    )
    conv.add_argument("--dry-run", action="store_true",
                      help="print the planned source -> BIDS paths and write nothing")
    conv.add_argument("--overwrite", action="store_true", help="replace existing BIDS outputs")
    conv.add_argument("--validate", action="store_true", help="run the BIDS validator afterwards")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.ieeg_type and args.datatype != "ieeg":
        parser.error("--ieeg-type requires --datatype ieeg")
    try:
        base = load_config(args.config) if args.config else Config()
        if args.regex is not None and base.rules:
            print("note: --regex replaces the rules of the configuration file", file=sys.stderr)
        config = base.with_options(
            regex=args.regex, datatype=args.datatype, ieeg_type=args.ieeg_type
        )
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

    report = convert(
        items, config, args.output, overwrite=args.overwrite, daysback=args.anonymize
    )
    if args.validate:
        report.validation = run_validator(args.output)
    print(report.render())
    return report.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
