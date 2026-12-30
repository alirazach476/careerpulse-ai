from __future__ import annotations

from ingestion.core.base import BaseConnector

from .aggregators import ArbeitnowConnector, HimalayasConnector, RemoteOKConnector
from .boards import AshbyConnector, GreenhouseConnector, LeverConnector, WorkableConnector
from .datasets import SkillzDunyaDatasetConnector
from .jobicy import JobicyConnector
from .remotive import RemotiveConnector
from .smartrecruiters import SmartRecruitersConnector

CONNECTORS: dict[str, type[BaseConnector]] = {
    "himalayas": HimalayasConnector,
    "arbeitnow": ArbeitnowConnector,
    "remoteok": RemoteOKConnector,
    "smartrecruiters": SmartRecruitersConnector,
    "skillzdunya_dataset": SkillzDunyaDatasetConnector,
    "workable": WorkableConnector,
    "remotive": RemotiveConnector,
    "jobicy": JobicyConnector,
    "greenhouse": GreenhouseConnector,
    "lever": LeverConnector,
    "ashby": AshbyConnector,
}
