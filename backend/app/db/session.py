"""Engine creation and the lock that keeps collection to a single active worker."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, func, select


def make_engine(database_url: str) -> Engine:
    return create_engine(
        database_url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10, "options": "-c timezone=utc"},
    )


@contextmanager
def advisory_lock(engine: Engine, key: str) -> Iterator[bool]:
    """Yield whether this process got the lock for `key`.

    The lock belongs to a dedicated session, so PostgreSQL releases it if the worker dies.
    """
    lock_id = func.hashtextextended(key, 0)
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        acquired = bool(connection.scalar(select(func.pg_try_advisory_lock(lock_id))))
        try:
            yield acquired
        finally:
            if acquired:
                try:
                    connection.execute(select(func.pg_advisory_unlock(lock_id)))
                except Exception:
                    # Never return a connection that may still hold the lock to the pool.
                    connection.invalidate()
                    raise
