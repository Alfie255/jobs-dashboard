import asyncio
import uuid
from datetime import timedelta
from types import SimpleNamespace

from db.accessors import jobs_dashboard as db_accessors
from db.models.jobs_dashboard import DashboardProfile
from mistralai.workflows.testing import create_test_worker
from mistralai.workflows.testing.fixtures import (
    clear_dependency_cache,
    event_loop,
    mock_upsert_search_attributes,
    setup_test_config,
    temporal_env,
)
from worker.job_schemas import JobAssessment, JobListing, RankingResponse

__all__ = [
    "clear_dependency_cache",
    "event_loop",
    "mock_upsert_search_attributes",
    "setup_test_config",
    "temporal_env",
]
from worker.job_sources import SourceError
from worker.workflows import job_discovery as discovery

JOB_ID = "11111111-1111-1111-1111-111111111111"


def listing() -> JobListing:
    return JobListing(
        dedup_key="fursa-product-manager-acme-remote",
        source="fursa",
        title="Product Manager",
        company="Acme",
        location="Remote",
        work_mode="remote",
        url="https://fursa.co.tz/job/product-manager/",
        description="Remote product role",
    )


async def test_job_discovery_orchestrates_sources_ranking_and_drafts(
    temporal_env, monkeypatch
) -> None:
    async def fake_get_profile() -> DashboardProfile:
        return DashboardProfile(
            target_roles="Remote product roles",
            work_mode="remote",
            location="",
            resume_text="Computer Science graduate with QA experience",
        )

    async def fake_fetch_source_jobs(
        source: str, keywords: str, location: str
    ) -> list[JobListing]:
        if source == "linkedin":
            raise SourceError("linkedin returned HTTP 403")
        return [listing()]

    async def fake_upsert_jobs(items: list[dict]) -> list[SimpleNamespace]:
        assert items[0]["title"] == "Product Manager"
        return [
            SimpleNamespace(
                id=uuid.UUID(JOB_ID),
                dedup_key=items[0]["dedup_key"],
                source=items[0]["source"],
                title=items[0]["title"],
                company=items[0]["company"],
                location=items[0]["location"],
                work_mode=items[0]["work_mode"],
                url=items[0]["url"],
                description=items[0]["description"],
            )
        ]

    async def fake_chat_parse_to_model(model, request) -> RankingResponse:
        assert model is RankingResponse
        return RankingResponse(
            assessments=[
                JobAssessment(
                    job_id=JOB_ID,
                    score=90,
                    reason="Remote product fit",
                    cover_note="Hello Acme",
                    application_summary="QA and documentation experience",
                    missing_information=[],
                )
            ]
        )

    stored_drafts = []

    async def fake_upsert_drafts(drafts: list[dict]) -> None:
        stored_drafts.extend(drafts)

    monkeypatch.setattr(db_accessors, "get_profile", fake_get_profile)
    monkeypatch.setattr("worker.job_sources.fetch_source_jobs", fake_fetch_source_jobs)
    monkeypatch.setattr(db_accessors, "upsert_jobs", fake_upsert_jobs)
    monkeypatch.setattr(db_accessors, "upsert_drafts", fake_upsert_drafts)
    monkeypatch.setattr(discovery, "chat_parse_to_model", fake_chat_parse_to_model)

    async with create_test_worker(
        temporal_env,
        workflows=[discovery.JobDiscoveryWorkflow],
        activities=[
            discovery.load_profile,
            discovery.fetch_jobs,
            discovery.store_jobs,
            discovery.rank_and_draft,
            discovery.store_drafts,
        ],
    ):
        handle = await temporal_env.client.start_workflow(
            "job-discovery",
            {
                "keywords": "product",
                "location": "remote",
                "sources": ["linkedin", "fursa"],
            },
            id="test-job-discovery",
            task_queue="test-task-queue",
            execution_timeout=timedelta(seconds=10),
        )
        result = await asyncio.wait_for(handle.result(), timeout=15)

    assert result["jobs"][0]["job_id"] == JOB_ID
    assert result["jobs"][0]["score"] == 90
    assert result["jobs"][0]["cover_note"] == "Hello Acme"
    assert any("linkedin" in error for error in result["errors"])
    assert stored_drafts[0]["job_id"] == JOB_ID
