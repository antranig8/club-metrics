from alembic import context
from app.config import DatabaseSettings
from app.db.models import Base
from app.db.session import make_engine

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported; set DATABASE_URL and run online.")

engine = context.config.attributes.get("engine")
if engine is None:
    engine = make_engine(DatabaseSettings().database_url.get_secret_value())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
if "engine" not in context.config.attributes:
    engine.dispose()
