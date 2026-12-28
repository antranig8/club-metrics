"""Who may use the hosted application. Every person has their own key and one role.

A key is 256 random bits, so its digest is safe to keep in the configuration and cannot be
guessed. Nothing about access is written to the database, whose login can only read.
"""

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

SESSION = timedelta(hours=12)
COOKIE = "__Host-clubmetrics"  # Browsers accept this prefix only over HTTPS, for one host.

_ENTRY = re.compile(r"([a-z0-9-]{1,32}):(owner|member):([0-9a-f]{64})")
_KEY = re.compile(r"cm_[\w-]{43}")


@dataclass(frozen=True)
class Person:
    name: str
    role: Literal["owner", "member"]
    digest: str


def new_key() -> tuple[str, str]:
    """A key to hand over once, and the digest to configure."""
    key = f"cm_{secrets.token_urlsafe(32)}"
    return key, _digest(key)


def parse_entry(value: str) -> Person:
    if not (found := _ENTRY.fullmatch(value)):
        raise ValueError("a person is name:role:digest, with a name of a-z, 0-9 and hyphens")
    return Person(*found.groups())


def parse_people(value: str) -> tuple[Person, ...]:
    people = [parse_entry(entry) for entry in value.replace(",", " ").split()]
    if len({p.name for p in people}) < len(people) or len({p.digest for p in people}) < len(people):
        raise ValueError("every person needs their own name and key")
    if not any(p.role == "owner" for p in people):
        raise ValueError("needs at least one owner")
    return tuple(people)


class Access:
    def __init__(self, people: tuple[Person, ...], secret: str) -> None:
        self._people = people
        self._secret = secret.encode()

    def sign_in(self, key: str, now: datetime) -> str | None:
        """Exchange a key for a session, which is a signed statement and stored nowhere."""
        if not _KEY.fullmatch(key):
            return None
        digest = _digest(key)
        for person in self._people:
            if hmac.compare_digest(person.digest, digest):
                expires = int((now + SESSION).timestamp())
                return f"{person.name}.{expires}.{self._sign(person, expires)}"
        return None

    def person(self, session: str | None, now: datetime) -> Person | None:
        name, _, rest = (session or "").partition(".")
        expires, _, signature = rest.partition(".")
        if not re.fullmatch(r"[0-9]{1,12}", expires) or int(expires) <= now.timestamp():
            return None
        for person in self._people:
            if person.name == name:
                # The signature covers the role and key, so changing either ends the session.
                valid = hmac.compare_digest(
                    self._sign(person, int(expires)).encode(), signature.encode()
                )
                return person if valid else None
        return None

    def _sign(self, person: Person, expires: int) -> str:
        statement = f"{person.name}.{person.role}.{person.digest}.{expires}"
        return hmac.new(self._secret, statement.encode(), hashlib.sha256).hexdigest()


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()
