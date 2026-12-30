"""store source-stated expiry on fact_job_postings"""
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("ALTER TABLE wh.fact_job_postings ADD COLUMN expires_at timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE wh.fact_job_postings DROP COLUMN expires_at")
