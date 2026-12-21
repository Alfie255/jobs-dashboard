import uuid
from datetime import UTC, datetime

from sqlmodel import col, select

from db.engine import get_session_maker
from db.models.jobs_dashboard import ApplicationDraft, DashboardProfile, Job

PROFILE_ID = 1


async def get_profile() -> DashboardProfile:
    async with get_session_maker()() as session:
        profile = await session.get(DashboardProfile, PROFILE_ID)
        if profile is None:
            profile = DashboardProfile(id=PROFILE_ID)
            session.add(profile)
            await session.commit()
            await session.refresh(profile)
        return profile


async def update_profile(
    *,
    target_roles: str,
    work_mode: str,
    location: str,
    resume_text: str | None = None,
    resume_filename: str | None = None,
) -> DashboardProfile:
    async with get_session_maker()() as session:
        profile = await session.get(DashboardProfile, PROFILE_ID)
        if profile is None:
            profile = DashboardProfile(id=PROFILE_ID)
            session.add(profile)
        profile.target_roles = target_roles
        profile.work_mode = work_mode
        profile.location = location
        if resume_text is not None:
            profile.resume_text = resume_text
        if resume_filename is not None:
            profile.resume_filename = resume_filename
        profile.updated_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(profile)
        return profile


async def upsert_jobs(listings: list[dict]) -> list[Job]:
    unique = {item["dedup_key"]: item for item in listings}
    async with get_session_maker()() as session:
        jobs: list[Job] = []
        for item in unique.values():
            job = await session.scalar(
                select(Job).where(Job.dedup_key == item["dedup_key"])
            )
            if job is None:
                job = Job(**item)
                session.add(job)
            else:
                for field in (
                    "source",
                    "title",
                    "company",
                    "location",
                    "work_mode",
                    "url",
                    "description",
                ):
                    setattr(job, field, item[field])
                job.last_seen_at = datetime.now(UTC)
            jobs.append(job)
        await session.commit()
        for job in jobs:
            await session.refresh(job)
        return jobs


async def list_jobs() -> list[tuple[Job, ApplicationDraft | None]]:
    async with get_session_maker()() as session:
        statement = (
            select(Job, ApplicationDraft)
            .outerjoin(ApplicationDraft, col(ApplicationDraft.job_id) == col(Job.id))
            .order_by(col(Job.last_seen_at).desc())
        )
        return list((await session.execute(statement)).all())


async def upsert_drafts(drafts: list[dict]) -> None:
    async with get_session_maker()() as session:
        for item in drafts:
            draft = await session.scalar(
                select(ApplicationDraft).where(
                    ApplicationDraft.job_id == uuid.UUID(str(item["job_id"]))
                )
            )
            if draft is None:
                draft = ApplicationDraft(**item)
                session.add(draft)
            else:
                draft.score = item["score"]
                draft.reason = item["reason"]
                draft.cover_note = item["cover_note"]
                draft.application_summary = item["application_summary"]
                draft.missing_information = item["missing_information"]
                draft.updated_at = datetime.now(UTC)
        await session.commit()
