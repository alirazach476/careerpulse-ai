"""raw landing tables + star-schema warehouse"""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
SQL = Path(__file__).resolve().parents[2] / "schema" / "0001_schema.sql"


def upgrade() -> None:
    op.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS wh CASCADE; DROP SCHEMA IF EXISTS raw CASCADE;"
               "DROP FUNCTION IF EXISTS public.normalize_company(text);")
