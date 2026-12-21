import asyncio
import base64
from typing import Annotated

from db.accessors.jobs_dashboard import get_profile, update_profile
from db.models.jobs_dashboard import DashboardProfile
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from utils.mistral import mistral_client, mistral_credential_configured

router = APIRouter()
MAX_RESUME_BYTES = 10_000_000


class ProfileResponse(BaseModel):
    target_roles: str
    work_mode: str
    location: str
    resume_text: str
    resume_filename: str | None

    @classmethod
    def from_profile(cls, profile: DashboardProfile) -> "ProfileResponse":
        return cls(
            target_roles=profile.target_roles,
            work_mode=profile.work_mode,
            location=profile.location,
            resume_text=profile.resume_text,
            resume_filename=profile.resume_filename,
        )


class ProfileUpdate(BaseModel):
    target_roles: str = Field(min_length=1, max_length=500)
    work_mode: str = Field(min_length=1, max_length=32)
    location: str = Field(max_length=200)
    resume_text: str | None = None
    resume_filename: str | None = Field(default=None, max_length=255)


def _ocr_pdf(content: bytes) -> str:
    encoded = base64.b64encode(content).decode("ascii")
    response = mistral_client().ocr.process(
        model="mistral-ocr-latest",
        document={
            "type": "document_url",
            "document_url": f"data:application/pdf;base64,{encoded}",
        },
    )
    return "\n\n".join(page.markdown for page in response.pages)


@router.get("", operation_id="get_profile", response_model=ProfileResponse)
async def read_profile() -> ProfileResponse:
    return ProfileResponse.from_profile(await get_profile())


@router.put("", operation_id="update_profile", response_model=ProfileResponse)
async def write_profile(update: ProfileUpdate) -> ProfileResponse:
    profile = await update_profile(
        target_roles=update.target_roles,
        work_mode=update.work_mode,
        location=update.location,
        resume_text=update.resume_text,
        resume_filename=update.resume_filename,
    )
    return ProfileResponse.from_profile(profile)


@router.post("/resume", operation_id="upload_resume", response_model=ProfileResponse)
async def upload_resume(file: Annotated[UploadFile, File()]) -> ProfileResponse:
    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume is larger than 10 MB")
    filename = file.filename or "resume"
    lowered = filename.lower()
    if lowered.endswith(".pdf") or file.content_type == "application/pdf":
        if not mistral_credential_configured():
            raise HTTPException(status_code=503, detail="Mistral OCR is not configured")
        try:
            resume_text = await asyncio.to_thread(_ocr_pdf, content)
        except Exception as error:
            raise HTTPException(
                status_code=502, detail="Could not read the PDF resume"
            ) from error
    elif lowered.endswith((".txt", ".md")) or (file.content_type or "").startswith(
        "text/"
    ):
        try:
            resume_text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise HTTPException(
                status_code=422, detail="Text resume must be UTF-8"
            ) from error
    else:
        raise HTTPException(status_code=415, detail="Upload a PDF, TXT, or MD resume")
    if not resume_text.strip():
        raise HTTPException(
            status_code=422, detail="The resume contains no readable text"
        )

    profile = await get_profile()
    updated = await update_profile(
        target_roles=profile.target_roles,
        work_mode=profile.work_mode,
        location=profile.location,
        resume_text=resume_text,
        resume_filename=filename,
    )
    return ProfileResponse.from_profile(updated)
