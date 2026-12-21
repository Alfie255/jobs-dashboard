from db.accessors.jobs_dashboard import list_jobs as list_job_rows
from db.models.jobs_dashboard import ApplicationDraft, Job
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter()


class JobResponse(BaseModel):
    job_id: str
    dedup_key: str
    source: str
    title: str
    company: str
    location: str
    work_mode: str
    url: str
    description: str
    score: int = Field(ge=0, le=100)
    reason: str
    cover_note: str
    application_summary: str
    missing_information: list[str] = Field(default_factory=list)

    @classmethod
    def from_row(cls, job: Job, draft: ApplicationDraft | None) -> "JobResponse":
        return cls(
            job_id=str(job.id),
            dedup_key=job.dedup_key,
            source=job.source,
            title=job.title,
            company=job.company,
            location=job.location,
            work_mode=job.work_mode,
            url=job.url,
            description=job.description,
            score=draft.score if draft else 0,
            reason=draft.reason if draft else "",
            cover_note=draft.cover_note if draft else "",
            application_summary=draft.application_summary if draft else "",
            missing_information=draft.missing_information.splitlines()
            if draft and draft.missing_information
            else [],
        )


@router.get("", operation_id="list_jobs", response_model=list[JobResponse])
async def read_jobs() -> list[JobResponse]:
    rows = await list_job_rows()
    return [JobResponse.from_row(job, draft) for job, draft in rows]
