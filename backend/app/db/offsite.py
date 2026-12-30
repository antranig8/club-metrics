"""Copies that may leave this computer: one encrypted file, a receipt, and a check of both.

The format is age (age-encryption.org), so a copy stays readable without this project. Whoever
makes copies holds only the public recipient and cannot read them back. Encryption does not
prove who made a file. The receipt does, if it is kept somewhere other than the copies.
"""

import os
import re
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from app.db.backup import BackupError, create_backup, file_digest

SUFFIX = ".tar.age"
_NAME = re.compile(r"clubmetrics-(\d{8}T\d{6}Z)\.tar\.age")


def new_identity(file: Path) -> str:
    """Write a new private key, never over an existing file, and return its public recipient."""
    identity = _age().x25519.Identity.generate()
    recipient = str(identity.to_public())
    try:
        descriptor = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise BackupError(f"{file} already exists") from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(f"# public key: {recipient}\n{identity}\n")
    return recipient


def create_sealed_backup(
    engine: Engine, folder: Path, recipient: str, now: datetime, receipts: Path | None = None
) -> dict[str, str]:
    """Back up, encrypt dump and manifest together, and leave only that file and its receipt."""
    age = _age()
    try:
        key = age.x25519.Recipient.from_str(recipient)
    except age.RecipientError:
        raise BackupError("BACKUP_RECIPIENT is not an age public key") from None
    receipts = receipts or folder
    for place in (folder, receipts):
        place.mkdir(parents=True, exist_ok=True)
    sealed = folder / f"clubmetrics-{now.astimezone(UTC):%Y%m%dT%H%M%SZ}{SUFFIX}"
    receipt, partial = receipts / f"{sealed.name}.sha256", sealed.with_suffix(".partial")
    try:
        partial.touch(exist_ok=False)
    except FileExistsError:
        raise BackupError(f"{sealed.name} already in progress") from None
    # From here on the partial file is this run's own, so only this run removes it.
    try:
        if sealed.exists() or receipt.exists():
            raise BackupError(f"{sealed.name} already exists")
        # Readable copies exist only here, in a folder other accounts cannot open.
        with tempfile.TemporaryDirectory(prefix="clubmetrics-") as private:
            manifest = create_backup(engine, Path(private), now)
            plain = Path(private) / "bundle.tar"
            with tarfile.open(plain, "w") as bundle:
                for part in (manifest.with_suffix(".dump"), manifest):
                    bundle.add(part, arcname=part.name)
            with plain.open("rb") as source, partial.open("wb") as output:
                age.encrypt_io(source, output, [key])
        digest = file_digest(partial)
        partial.rename(sealed)
        # Last: a copy without a receipt is unfinished. The format is that of sha256sum.
        receipt.write_text(f"{digest}  {sealed.name}\n", encoding="utf-8", newline="\n")
    finally:
        partial.unlink(missing_ok=True)
    return {"written": str(sealed), "receipt": str(receipt), "sha256": digest}


@contextmanager
def opened(sealed: Path, identity_file: Path, sha256: str | None = None) -> Iterator[Path]:
    """Decrypt a copy into a private folder for as long as it is needed; yields its manifest."""
    age = _age()
    if sha256 is not None and file_digest(sealed) != sha256.strip().lower():
        raise BackupError("the copy does not match the given checksum")
    try:
        lines = identity_file.read_text(encoding="utf-8").splitlines()
        secrets = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
        identities = [age.x25519.Identity.from_str(secret) for secret in secrets]
    except (OSError, ValueError, age.IdentityError):
        raise BackupError("unusable identity file") from None
    with tempfile.TemporaryDirectory(prefix="clubmetrics-") as private:
        plain = Path(private) / "bundle.tar"
        try:
            with sealed.open("rb") as source, plain.open("wb") as output:
                age.decrypt_io(source, output, identities)
            with tarfile.open(plain) as bundle:
                parts = bundle.getmembers()
                names = {Path(part.name).suffix: part.name for part in parts if part.isfile()}
                if len(parts) != 2 or set(names) != {".dump", ".json"}:
                    raise BackupError("the copy does not hold one dump and its manifest")
                bundle.extractall(private, filter="data")
        except (OSError, tarfile.TarError, age.DecryptError):
            raise BackupError("the copy is damaged or was made for another key") from None
        yield Path(private) / names[".json"]


def check_copies(
    folder: Path, receipts: Path | None, now: datetime, max_age: timedelta, keep: int
) -> dict[str, Any]:
    """Check the copies where they ended up against their receipts. Needs neither key nor
    database, so it can run apart from whatever makes the copies."""
    problems, good = [], []
    receipts = receipts or folder
    for copy in sorted(folder.glob(f"*{SUFFIX}")):
        if not (stamp := _NAME.fullmatch(copy.name)):
            continue
        try:
            stated = (receipts / f"{copy.name}.sha256").read_text(encoding="utf-8").split()
        except OSError:
            stated = []
        if len(stated) != 2 or stated[1] != copy.name:
            problems.append(f"{copy.name} has no receipt")
        elif stated[0] != file_digest(copy):
            problems.append(f"{copy.name} differs from its receipt")
        else:
            made = datetime.strptime(stamp[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            good.append((made, copy.name))
    issued = sorted(path.name.removesuffix(".sha256") for path in receipts.glob("*.sha256"))
    if issued and not (folder / issued[-1]).exists():
        problems.append(f"{issued[-1]} did not arrive")
    newest = max(good, default=None)
    if newest is None:
        problems.append("there is no verified copy")
    elif not timedelta(minutes=-5) <= now - newest[0] <= max_age:
        problems.append(f"the newest verified copy is from {newest[0].isoformat()}")
    if len(good) < keep:
        problems.append(f"{len(good)} verified copies exist, fewer than {keep}")
    return {
        "verified": len(good),
        "newest": newest and newest[0].isoformat(),
        "problems": problems,
    }


def _age() -> Any:
    try:
        import pyrage
    except ImportError:
        raise BackupError("encryption is not installed; run: uv sync --extra backup") from None
    return pyrage
