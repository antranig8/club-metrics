"""Print the application's API description, from which the client's types are generated."""

import json

from app.api.access import Access
from app.api.server import create_app
from app.config import AppSettings
from sqlalchemy import create_engine

# Nothing connects. The routes and their types need no database.
URL = "postgresql+psycopg://nobody@localhost/none"
app = create_app(
    create_engine(URL),
    AppSettings(_env_file=None, APP_DATABASE_URL=URL, ea_club_id="0"),
    access=Access((), ""),  # Adds the hosted application's sign-in routes.
)
print(json.dumps(app.openapi()))
