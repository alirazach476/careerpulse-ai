"""MLflow set-up shared by all models: a local SQLite store in mlruns/, no server needed. Open the UI with: mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db"""
from __future__ import annotations

import os
from pathlib import Path

import mlflow

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")


def start(experiment: str) -> None:
    (ROOT / "mlruns").mkdir(exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlruns/mlflow.db').as_posix()}")
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(ROOT / "mlruns/artifacts" / experiment).as_uri())
    mlflow.set_experiment(experiment)


def register(name: str, run_id: str, source: str) -> str:
    """Adds a new version of a registered model that points at a saved file (the models here are plain scikit-learn or LightGBM objects in a joblib file)."""
    from mlflow import MlflowClient

    c = MlflowClient()
    try:
        c.create_registered_model(name)
    except mlflow.exceptions.MlflowException:
        pass
    return c.create_model_version(name, source=source, run_id=run_id).version
