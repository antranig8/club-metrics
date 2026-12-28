"""Command line entry point."""

import argparse
import json
import logging
import signal
import sys
import threading
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.api.access import new_key, parse_entry
from app.config import AppSettings, BackupSettings, DatabaseSettings, Settings
from app.db.backup import BackupError, create_backup, restore_backup
from app.db.offsite import SUFFIX, check_copies, create_sealed_backup, new_identity, opened
from app.db.roles import require_collector
from app.db.session import make_engine
from app.ea.client import EAClient, EAError
from app.ingestion.collector import Collector, record_baseline
from app.ingestion.status import collection_status
from app.ingestion.worker import beat, run_worker, unattended_cycle, wait_for_stop
from app.judging.classification import classify_club
from app.judging.evidence import configured_club, evidence_report
from app.judging.observations import check_observation
from app.judging.policy import DEFAULT_POLICY, load_policy
from app.judging.validation import check_screen_rosters, validation_report, write_screen_template

INSUFFICIENT_PRIVILEGE = "42501"  # PostgreSQL's code for a refused statement.


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key in observation: {key}")
        result[key] = value
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="club-metrics")
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="find a club's EA ID by name")
    search.add_argument("name")
    search.add_argument("--platform", default="common-gen5")
    commands.add_parser("backfill", help="import everything EA currently offers, then exit")
    collect = commands.add_parser("collect", help="run one collection cycle, then exit")
    collect.add_argument(
        "--unattended", action="store_true", help="for schedulers; needs UNATTENDED_UNTIL"
    )
    collect.add_argument(
        "--classify", action="store_true", help="then classify, also after a partial cycle"
    )
    commands.add_parser("worker", help="collect continuously; needs UNATTENDED_UNTIL")
    status = commands.add_parser("status", help="report freshness and gaps; exits 1 when stale")
    status.add_argument(
        "--strict", action="store_true", help="also exit 1 when anything needs attention"
    )
    app = commands.add_parser("app", help="serve the private application on this computer only")
    app.add_argument("--port", type=int, default=8000)
    key = commands.add_parser("key", help="create one person's key for the hosted application")
    key.add_argument("name", help="lowercase letters, digits and hyphens; not a gamertag")
    key.add_argument("--role", choices=["owner", "member"], default="member")
    backup = commands.add_parser("backup", help="write a verified copy of the database")
    backup.add_argument("folder", type=Path)
    backup.add_argument(
        "--receipts",
        type=Path,
        metavar="FOLDER",
        help="keep an encrypted copy's receipt apart; needs BACKUP_RECIPIENT",
    )
    backup_key = commands.add_parser("backup-key", help="create the key that opens backups")
    backup_key.add_argument("file", type=Path, help="new file for the private half")
    check = commands.add_parser(
        "backup-check", help="verify encrypted copies where they are kept; exits 1 on a problem"
    )
    check.add_argument("folder", type=Path)
    check.add_argument("--receipts", type=Path, metavar="FOLDER", help="default: with the copies")
    check.add_argument("--max-age-hours", type=float, default=26, metavar="HOURS")
    check.add_argument("--keep", type=int, default=2, metavar="COPIES", help="fewest acceptable")
    restore = commands.add_parser(
        "restore", help="fill the empty RESTORE_DATABASE_URL and compare it with the original"
    )
    restore.add_argument("manifest", type=Path, help="the .json file next to the dump, or a .age")
    restore.add_argument("--identity", type=Path, metavar="FILE", help="the key, for a .age file")
    restore.add_argument("--sha256", metavar="DIGEST", help="from the copy's receipt")
    baseline = commands.add_parser("baseline", help="record an in-game observation")
    baseline.add_argument("file", type=Path, help="JSON file; its contents are stored as given")
    commands.add_parser("classify", help="classify stored matches from the collected evidence")
    evidence = commands.add_parser(
        "evidence", help="report what the stored data can support; no scores or ranking"
    )
    evidence.add_argument("--policy", type=Path, default=DEFAULT_POLICY, help="TOML file")
    validate = commands.add_parser(
        "validate", help="test what EA's statistics mean against stored matches and screens"
    )
    validate.add_argument(
        "--template", type=Path, metavar="FILE", help="write a blank form for in-game screens"
    )
    validate.add_argument("--match", metavar="ID", help="EA match for the form; default latest")
    validate.add_argument(
        "--statistics",
        nargs="+",
        metavar="NAME",
        help="limit the blank form to selected statistics",
    )
    args = parser.parse_args(argv)
    if args.command == "validate" and (args.match or args.statistics) and not args.template:
        parser.error("--match and --statistics require --template")
    sealed = args.command == "restore" and args.manifest.name.endswith(SUFFIX)
    if args.command == "restore" and sealed != bool(args.identity):
        parser.error(f"--identity belongs to a {SUFFIX} file, which needs it")
    if args.command == "restore" and args.sha256 and not sealed:
        parser.error(f"--sha256 belongs to a {SUFFIX} file")
    if args.command == "collect" and args.classify and not args.unattended:
        parser.error("--classify requires --unattended")

    # Names may contain characters that a legacy Windows console encoding cannot print.
    sys.stdout.reconfigure(errors="replace")
    if args.command == "search":
        logging.basicConfig(level="WARNING")
        return _search(args.name, args.platform)
    if args.command == "key":
        return _new_key(args.name, args.role)
    if args.command == "backup-key":
        return _new_backup_key(args.file)

    try:
        if args.command == "backup-check":
            return _check_copies(args, BackupSettings())
        # A copy must be possible without knowing which club it holds.
        copying = args.command in ("backup", "restore")
        kinds = {"backup": DatabaseSettings, "restore": DatabaseSettings, "app": AppSettings}
        settings = kinds.get(args.command, Settings)()
        recipient = BackupSettings().backup_recipient if args.command == "backup" else None
    except ValidationError as exc:
        for error in exc.errors():
            name = ".".join(str(part) for part in error["loc"]).upper()
            print(f"configuration error: {name}: {error['msg']}", file=sys.stderr)
        return 2
    if copying:
        return _copy_database(args, settings, recipient)
    logging.basicConfig(
        level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.command == "app":
        return _serve(settings, args.port)

    engine = make_engine(settings.database_url.get_secret_value())
    now = datetime.now(UTC)
    if args.command == "status":
        report = collection_status(engine, settings, now)
        print(json.dumps(report, indent=2, default=lambda value: value.isoformat()))
        return 0 if report["healthy"] and not (args.strict and report["attention"]) else 1
    if args.command == "baseline":
        try:
            raw = json.loads(
                args.file.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys
            )
            observation = check_observation(raw, now)
            if observation.screens:
                check_screen_rosters(engine, configured_club(engine, settings), observation, now)
            record_baseline(engine, settings, raw, now)
        except (LookupError, ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) != INSUFFICIENT_PRIVILEGE:
                raise
            print("only the database owner's login may record an observation", file=sys.stderr)
            return 1
        return 0

    if args.command in ("classify", "evidence", "validate"):
        try:
            club_id = configured_club(engine, settings)
            if args.command == "classify":
                report = {"new_conclusions": classify_club(engine, club_id, now)}
            elif args.command == "validate" and args.template:
                match_id = write_screen_template(
                    engine, club_id, args.template, args.match, args.statistics
                )
                report = {"ea_match_id": match_id, "written": str(args.template)}
            elif args.command == "validate":
                report = validation_report(engine, club_id)
            else:
                report = evidence_report(engine, club_id, load_policy(args.policy))
        except (LookupError, RuntimeError, ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, default=lambda value: value.isoformat()))
        return 0

    unattended = args.command == "worker" or (args.command == "collect" and args.unattended)
    if unattended and not settings.allows_unattended(now):
        print(
            "unattended collection is not authorized: UNATTENDED_UNTIL is unset or has passed, "
            f"or UNATTENDED_CLUB is not {settings.club_key}",
            file=sys.stderr,
        )
        return 3
    if args.command == "collect" and unattended:
        # Before EA is asked for anything. A worker on the owner's own computer is exempt.
        try:
            require_collector(engine)
        except (PermissionError, SQLAlchemyError) as exc:
            problem = exc if isinstance(exc, PermissionError) else type(exc).__name__
            print(f"collection cannot start: {problem}", file=sys.stderr)
            return 1

    stop = threading.Event()
    wait = partial(wait_for_stop, stop)
    client = EAClient(settings.ea_platform, sleep=wait)
    collector = Collector(engine, client, settings)
    heartbeat_url = str(settings.heartbeat_url) if settings.heartbeat_url else None
    cycle = partial(unattended_cycle, collector, heartbeat_url)
    if args.command == "collect" and args.classify:

        def classify() -> None:
            classify_club(engine, configured_club(engine, settings), datetime.now(UTC))

        job = str(settings.job_heartbeat_url) if settings.job_heartbeat_url else None
        cycle = partial(cycle, follow_up=classify, job_heartbeat_url=job)
    try:
        if args.command == "worker":
            for signum in (signal.SIGINT, signal.SIGTERM):
                signal.signal(signum, lambda *_: stop.set())

            def wait_while_authorized(seconds: float) -> bool:
                return wait(seconds) or not settings.allows_unattended(datetime.now(UTC))

            run_worker(cycle, settings.poll_interval_seconds, wait_while_authorized)
            return 0
        result = (
            cycle() if unattended else collector.run(force_aggregates=args.command != "collect")
        )
        return 0 if result.status in ("success", "skipped") and not result.follow_up_failed else 1
    finally:
        client.close()
        engine.dispose()


def _new_key(name: str, role: str) -> int:
    key, digest = new_key()
    entry = f"{name}:{role}:{digest}"
    try:
        parse_entry(entry)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"Give this to the person. It is not stored and cannot be shown again:\n{key}\n")
    print(f"Add this to APP_PEOPLE:\n{entry}")
    return 0


def _serve(settings: AppSettings, port: int) -> int:
    try:
        from app.api.server import serve
    except ImportError:
        print("the application is not installed; run: uv sync --extra app", file=sys.stderr)
        return 1
    try:
        serve(settings, port)
    except (LookupError, PermissionError, SQLAlchemyError) as exc:
        problem = type(exc).__name__ if isinstance(exc, SQLAlchemyError) else exc
        print(f"the application cannot start: {problem}", file=sys.stderr)
        return 1
    return 0


def _new_backup_key(file: Path) -> int:
    try:
        recipient = new_identity(file)
    except (BackupError, OSError) as exc:
        print(f"backup-key failed: {exc}", file=sys.stderr)
        return 1
    print(f"{file} opens every copy made for it. Without it they are lost. Move it off this")
    print(f"computer and keep a second one elsewhere.\n\nBACKUP_RECIPIENT={recipient}")
    return 0


def _check_copies(args: argparse.Namespace, settings: BackupSettings) -> int:
    age = timedelta(hours=args.max_age_hours)
    try:
        report = check_copies(args.folder, args.receipts, datetime.now(UTC), age, args.keep)
    except OSError as exc:
        print(f"backup-check failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    if report["problems"]:
        return 1
    beat(str(settings.backup_heartbeat_url) if settings.backup_heartbeat_url else None)
    return 0


def _copy_database(
    args: argparse.Namespace, settings: DatabaseSettings, recipient: str | None
) -> int:
    if args.command == "backup" and args.receipts and recipient is None:
        # Only a copy that leaves this computer has a receipt, and it must never be readable.
        print("--receipts needs BACKUP_RECIPIENT; nothing was written", file=sys.stderr)
        return 2
    url = settings.database_url if args.command == "backup" else settings.restore_database_url
    if url is None:
        print("RESTORE_DATABASE_URL is not set", file=sys.stderr)
        return 2
    engine = make_engine(url.get_secret_value())
    try:
        now = datetime.now(UTC)
        if args.command == "backup" and recipient is not None:
            report = create_sealed_backup(engine, args.folder, recipient, now, args.receipts)
        elif args.command == "backup":
            report = {"written": str(create_backup(engine, args.folder, now))}
        elif args.identity:
            with opened(args.manifest, args.identity, args.sha256) as manifest:
                report = restore_backup(engine, manifest)
        else:
            report = restore_backup(engine, args.manifest)
    except (BackupError, OSError, SQLAlchemyError) as exc:
        # Database errors can quote rows, so only their type is shown.
        problem = exc if isinstance(exc, BackupError) else type(exc).__name__
        print(f"{args.command} failed: {problem}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(json.dumps(report, indent=2))
    return 0


def _search(name: str, platform: str) -> int:
    client = EAClient(platform)
    try:
        clubs = client.search_clubs(name)
    except EAError as exc:
        print(f"search failed: {exc}", file=sys.stderr)
        return 1
    finally:
        client.close()
    for club in clubs:
        print(f"{club.get('clubId')}\t{club.get('clubName')}\t{club.get('gamesPlayed')} games")
    return 0


if __name__ == "__main__":
    sys.exit(main())
