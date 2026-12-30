"""Engine creation and the lock that keeps collection to a single active worker."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, create_engine, func, select
from sqlalchemy.exc import DBAPIError

log = logging.getLogger(__name__)


def make_engine(
    database_url: str, *, read_only: bool = False, statement_seconds: int | None = None, **pool: int
) -> Engine:
    options = "-c timezone=utc" + (
        " -c default_transaction_read_only=on -c search_path=public" if read_only else ""
    )
    if statement_seconds:
        options += f" -c statement_timeout={statement_seconds}s"
    return create_engine(
        database_url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10, "options": options},
        **pool,
    )


@contextmanager
def advisory_lock(
    engine: Engine, key: str, lease_seconds: int | None = None
) -> Iterator[Connection | None]:
    """Yield the lock-owning connection, or None on contention.

    The lock belongs to a dedicated session, so PostgreSQL releases it if the worker dies. A
    host that freezes instead can leave that session open for hours. PostgreSQL ends idle sessions
    after the lease. Collection must use this same connection for every transaction.
    Without a lease the lock is held until the process ends.
    """
    lock_id = func.hashtextextended(key, 0)
    with engine.connect() as connection:
        timeout = f"{lease_seconds or 0}s"
        _set_idle_timeout(connection, timeout)
        acquired = bool(connection.scalar(select(func.pg_try_advisory_lock(lock_id))))
        connection.commit()
        try:
            yield connection if acquired else None
        finally:
            try:
                connection.rollback()
                if connection.invalidated:
                    log.warning("collection lock lost")
                elif acquired:
                    connection.execute(select(func.pg_advisory_unlock(lock_id)))
                if not connection.invalidated:
                    _set_idle_timeout(connection, "0")
                    connection.commit()
            except DBAPIError:
                # Closing the connection releases the lock if the lease has not already. Never
                # return a connection that may still hold it to the pool.
                log.warning("the collection lock's connection was lost before the cycle ended")
                connection.invalidate()


def _set_idle_timeout(connection: Connection, value: str) -> None:
    connection.execute(
        select(
            func.set_config("idle_session_timeout", value, False),
            func.set_config("idle_in_transaction_session_timeout", value, False),
        )
    )
