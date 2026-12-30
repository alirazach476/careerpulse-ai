import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()
url = os.environ["DATABASE_URL"]  # never hard-coded; supplied by env/.env


def run() -> None:
    engine = create_engine(url)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=None, version_table_schema="public")
        with context.begin_transaction():
            context.run_migrations()


run()
