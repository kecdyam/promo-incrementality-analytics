"""Command line: python -m promolens <command>"""

from __future__ import annotations

import argparse
import logging
import sys

from promolens import analyze, ingest, landing, log, report, validate, warehouse
from promolens.config import load_settings

logger = logging.getLogger("promolens")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="promolens", description="Campaign incrementality pipeline")
    commands = root.add_subparsers(dest="command", required=True)
    for name, text in {
        "run": "every step below, in order",
        "ingest": "download the source files and convert them to Parquet",
        "validate": "check the source contract",
        "warehouse": "build the star schema and marts",
        "analyze": "run the SQL analysis and statistical models",
        "report": "write the dashboard and summary documents",
    }.items():
        command = commands.add_parser(name, help=text)
        if name in ("run", "warehouse"):
            command.add_argument("--full-refresh", action="store_true", help="rebuild from empty")
            command.add_argument("--reload-week", type=int, action="append", default=[],
                                 help="load this week again, for a late correction (repeatable)")
        if name == "warehouse":
            command.add_argument("--through-week", type=int, help="stop after this retail week")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    settings = load_settings()
    log.configure(settings.log_level)
    everything = args.command == "run"
    try:
        if everything or args.command == "ingest":
            with log.step(logger, "ingest"):
                changed = ingest.ingest(settings)
                if changed or not (settings.landing_dir / "holidays.parquet").exists():
                    landing.build_landing(settings)
        if everything or args.command == "validate":
            with log.step(logger, "validate"):
                checks = validate.validate(settings.landing_dir)
                settings.output_dir.mkdir(parents=True, exist_ok=True)
                checks.to_csv(settings.output_dir / "source_checks.csv", index=False, lineterminator="\n")
        if everything or args.command == "warehouse":
            with log.step(logger, "warehouse"):
                warehouse.build(settings, getattr(args, "through_week", None),
                                args.full_refresh, set(args.reload_week))
        if everything or args.command == "analyze":
            with log.step(logger, "analyze"):
                analyze.analyze(settings)
        if everything or args.command == "report":
            with log.step(logger, "report"):
                report.render(settings)
    except (ingest.IngestionError, validate.DataContractError, warehouse.QualityError) as error:
        logger.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
