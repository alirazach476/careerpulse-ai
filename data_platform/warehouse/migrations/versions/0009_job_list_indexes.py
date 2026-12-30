"""indexes for the job list"""
from pathlib import Path

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute((Path(__file__).parents[2] / "schema/0009_job_list_indexes.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS wh.fact_job_ads_country_newest_idx, wh.fact_job_ads_newest_idx")
