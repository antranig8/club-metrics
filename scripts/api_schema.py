"""Print the application's API description, from which the client's types are generated."""

import json

from app.api.server import create_app
from app.config import Settings
from sqlalchemy import create_engine

# Nothing connects. The routes and their types need no database.
URL = "postgresql+psycopg://nobody@localhost/none"
app = create_app(create_engine(URL), Settings(_env_file=None, database_url=URL, ea_club_id="0"))
print(json.dumps(app.openapi()))
