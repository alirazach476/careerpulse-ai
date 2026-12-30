"""career path tables for the roadmaps"""
from pathlib import Path

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((Path(__file__).parents[2] / "schema/0010_career_paths.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS wh.career_path_pair, wh.career_path_skill, wh.career_path")
