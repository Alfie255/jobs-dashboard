from pydantic import BaseModel, Field


class SearchInput(BaseModel):
    keywords: str = ""
    location: str = ""
    sources: list[str] = Field(default_factory=lambda: ["linkedin", "indeed", "fursa"])


class ProfileSettings(BaseModel):
    target_roles: str
    work_mode: str
    location: str
    has_resume: bool


class JobListing(BaseModel):
    dedup_key: str
    source: str
    title: str
    company: str = ""
    location: str = ""
    work_mode: str = "unknown"
    url: str
    description: str = ""


class StoredJob(BaseModel):
    job_id: str
    dedup_key: str
    source: str
    title: str
    company: str = ""
    location: str = ""
    work_mode: str = "unknown"
    url: str
    description: str = ""


class DraftResult(BaseModel):
    job_id: str
    score: int = Field(ge=0, le=100)
    reason: str
    cover_note: str = ""
    application_summary: str = ""
    missing_information: list[str] = Field(default_factory=list)


class JobResult(StoredJob):
    score: int = 0
    reason: str = ""
    cover_note: str = ""
    application_summary: str = ""
    missing_information: list[str] = Field(default_factory=list)


class SearchOutput(BaseModel):
    jobs: list[JobResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class JobAssessment(BaseModel):
    job_id: str
    score: int = Field(ge=0, le=100)
    reason: str
    cover_note: str = ""
    application_summary: str = ""
    missing_information: list[str] = Field(default_factory=list)


class RankingResponse(BaseModel):
    assessments: list[JobAssessment]
