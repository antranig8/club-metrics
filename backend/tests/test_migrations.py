from alembic import command
from app.db.models import Base
from sqlalchemy import inspect, text


def test_migrations_create_exactly_the_models(migrated_engine, alembic_config):
    tables = set(inspect(migrated_engine).get_table_names())
    assert tables == {table.name for table in Base.metadata.sorted_tables} | {"alembic_version"}
    command.check(alembic_config)  # Raises if models and migrations have drifted apart.


def test_downgrade_and_upgrade_round_trip(migrated_engine, alembic_config):
    command.downgrade(alembic_config, "base")
    assert inspect(migrated_engine).get_table_names() == ["alembic_version"]
    command.upgrade(alembic_config, "head")
    with migrated_engine.connect() as connection:
        assert connection.scalar(text("select count(*) from matches")) == 0
