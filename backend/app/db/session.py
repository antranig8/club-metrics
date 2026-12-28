"""Engine creation and the lock that keeps collection to a single active worker."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, create_engine, func, select
from sqlalchemy.exc import DBAPIError

log = logging.getLogger(__name__)


def make_engine(database_url: str, *, read_only: bool = False) -> Engine:
    options = "-c timezone=utc" + (" -c default_transaction_read_only=on" if read_only else "")
    return create_engine(
        database_url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10, "options": options},
    )


@contextmanager
def advisory_lock(engine: Engine, key: str, lease_seconds: int | None = None) -> Iterator[bool]:
    """Yield whether this process got the lock for `key`.

    The lock belongs to a dedicated session, so PostgreSQL releases it if the worker dies. A
    host that freezes instead can leave that session open for hours. It stays idle while the
    lock is held, so PostgreSQL ends it after `lease_seconds`, which must exceed the work.
    Without a lease the lock is held until the process ends.
    """
    lock_id = func.hashtextextended(key, 0)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        _set_idle_timeout(connection, f"{lease_seconds or 0}s")
        acquired = bool(connection.scalar(select(func.pg_try_advisory_lock(lock_id))))
        try:
            yield acquired
        finally:
            try:
                if acquired:
                    connection.execute(select(func.pg_advisory_unlock(lock_id)))
                _set_idle_timeout(connection, "0")
            except DBAPIError:
                # Closing the connection releases the lock if the lease has not already. Never
                # return a connection that may still hold it to the pool.
                log.warning("the collection lock's connection was lost before the cycle ended")
                connection.invalidate()


def _set_idle_timeout(connection: Connection, value: str) -> None:
    connection.execute(select(func.set_config("idle_session_timeout", value, False)))
