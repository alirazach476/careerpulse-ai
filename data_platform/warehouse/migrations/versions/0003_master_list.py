"""tables for the master job list (1.6 million rows)"""
from pathlib import Path

from alembic import op

revision = "0003"
down_revision = "0002"
SQL = Path(__file__).resolve().parents[2] / "schema" / "0003_master.sql"


def upgrade() -> None:
    op.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS wh.bridge_ad_skill, wh.job_ad_texts, wh.fact_job_ads, wh.dim_skill, wh.dim_employer, "
               "wh.dim_country, wh.dim_dataset, raw.master_landing_skills, raw.master_landing, raw.master_loads CASCADE")
