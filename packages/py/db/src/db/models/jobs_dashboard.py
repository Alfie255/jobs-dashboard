import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, Text
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class DashboardProfile(SQLModel, table=True):
    __tablename__ = "jobs_dashboard_profile"

    id: int = Field(default=1, primary_key=True)
    target_roles: str = Field(default="Remote product and technology roles")
    work_mode: str = Field(default="remote")
    location: str = Field(default="")
    resume_text: str = Field(default="", sa_column=Column(Text, nullable=False))
    resume_filename: str | None = Field(default=None, max_length=255)
    updated_at: datetime = Field(default_factory=utc_now)


class Job(SQLModel, table=True):
    __tablename__ = "jobs_dashboard_job"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    dedup_key: str = Field(unique=True, index=True, max_length=64)
    source: str = Field(max_length=32)
    title: str
    company: str = Field(default="")
    location: str = Field(default="")
    work_mode: str = Field(default="unknown", max_length=32)
    url: str = Field(max_length=2048)
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    first_seen_at: datetime = Field(default_factory=utc_now)
    last_seen_at: datetime = Field(default_factory=utc_now)


class ApplicationDraft(SQLModel, table=True):
    __tablename__ = "jobs_dashboard_application_draft"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    job_id: uuid.UUID = Field(
        foreign_key="jobs_dashboard_job.id", unique=True, index=True
    )
    score: int = Field(ge=0, le=100)
    reason: str = Field(sa_column=Column(Text, nullable=False))
    cover_note: str = Field(default="", sa_column=Column(Text, nullable=False))
    application_summary: str = Field(default="", sa_column=Column(Text, nullable=False))
    missing_information: str = Field(default="", sa_column=Column(Text, nullable=False))
    updated_at: datetime = Field(default_factory=utc_now)
