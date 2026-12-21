from types import SimpleNamespace

import pytest
from api.routers.api.dashboard import jobs as jobs_module
from api.routers.api.dashboard import profile as profile_module
from api.routers.api.dashboard import require_caller
from api.routers.api.dashboard import searches as searches_module
from conftest import build_app
from db.models.jobs_dashboard import ApplicationDraft, DashboardProfile, Job
from fastapi.testclient import TestClient

AUTH = {"x-apps-token": "test"}


@pytest.fixture
def private_client() -> TestClient:
    app = build_app()
    app.dependency_overrides[require_caller] = lambda: None
    return TestClient(app)


def test_dashboard_routes_require_a_caller() -> None:
    client = TestClient(build_app())

    assert client.get("/api/profile").status_code == 401


def test_profile_round_trip(
    private_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile = DashboardProfile(
        target_roles="Remote product roles",
        work_mode="remote",
        location="",
        resume_text="Computer Science graduate",
        resume_filename="resume.pdf",
    )

    async def fake_get_profile() -> DashboardProfile:
        return profile

    async def fake_update_profile(**kwargs) -> DashboardProfile:
        assert kwargs["target_roles"] == "Remote product roles"
        return profile

    monkeypatch.setattr(profile_module, "get_profile", fake_get_profile)
    monkeypatch.setattr(profile_module, "update_profile", fake_update_profile)

    response = private_client.get("/api/profile", headers=AUTH)
    assert response.status_code == 200
    assert response.json()["resume_filename"] == "resume.pdf"

    response = private_client.put(
        "/api/profile",
        headers=AUTH,
        json={
            "target_roles": "Remote product roles",
            "work_mode": "remote",
            "location": "",
            "resume_text": "Computer Science graduate",
            "resume_filename": "resume.pdf",
        },
    )
    assert response.status_code == 200


def test_jobs_include_draft_and_missing_information(
    private_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = Job(
        dedup_key="abc123",
        source="fursa",
        title="Product Manager",
        company="Acme",
        location="Remote",
        work_mode="remote",
        url="https://fursa.co.tz/job/product-manager/",
        description="Product role",
    )
    draft = ApplicationDraft(
        job_id=job.id,
        score=87,
        reason="Remote product fit",
        cover_note="Hello",
        application_summary="QA and documentation experience",
        missing_information="Salary range",
    )

    async def fake_list_jobs():
        return [(job, draft)]

    monkeypatch.setattr(jobs_module, "list_job_rows", fake_list_jobs)

    response = private_client.get("/api/jobs", headers=AUTH)
    assert response.status_code == 200
    data = response.json()[0]
    assert data["score"] == 87
    assert data["missing_information"] == ["Salary range"]


def test_search_starts_the_discovery_workflow(
    private_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    class Workflows:
        async def execute_workflow_async(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                execution_id="exec-1", result={"jobs": [], "errors": []}
            )

    class Client:
        workflows = Workflows()

    monkeypatch.setattr(searches_module, "mistral_client", lambda **kwargs: Client())

    response = private_client.post(
        "/api/searches",
        headers=AUTH,
        json={"keywords": "product", "location": "remote", "sources": ["fursa"]},
    )
    assert response.status_code == 200
    assert response.json()["execution_id"] == "exec-1"
    assert calls[0]["workflow_identifier"] == "job-discovery"
    assert calls[0]["input"]["sources"] == ["fursa"]


def test_no_application_submission_route_exists() -> None:
    paths = build_app().openapi()["paths"]

    assert not any("apply" in path or "submit" in path for path in paths)
