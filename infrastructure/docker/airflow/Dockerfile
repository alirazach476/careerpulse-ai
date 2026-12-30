# Airflow itself, plus two separate Python environments so that project packages never clash with Airflow's own.
FROM apache/airflow:2.10.5-python3.12
RUN python -m venv /opt/airflow/jobs && /opt/airflow/jobs/bin/pip install --no-cache-dir \
      httpx==0.29.0 pydantic==2.14.4 pyyaml==6.0.5 pyarrow==27.0.0 beautifulsoup4==4.15.0 structlog==26.1.0 \
      "psycopg[binary]==3.3.10" python-dotenv==1.2.4 alembic==1.20.1 sqlalchemy==2.1.10 \
      pandas==3.1.2 scipy==1.18.1 statsmodels==0.15.0
RUN python -m venv /opt/airflow/dbt && /opt/airflow/dbt/bin/pip install --no-cache-dir dbt-postgres==1.11.0 "dbt-core>=1.10.5"
