from datetime import datetime, timezone
from typing import Optional, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Candidate(BaseModel):
    candidate_id: str = Field(
        default_factory=lambda: str(uuid4())
    )

    job_id: str

    full_name: str
    email: str
    phone: Optional[str] = None

    skills: list[str] = Field(default_factory=list)
    experience_years: float = Field(default=0, ge=0)
    education: Optional[str] = None
    summary: Optional[str] = None

    resume_filename: Optional[str] = None
    resume_path: Optional[str] = None

    application_status: Literal[
        "applied",
        "under_review",
        "shortlisted",
        "rejected",
        "interview_scheduled",
        "selected"
    ] = "applied"

    match_score: Optional[float] = Field(
        default=None,
        ge=0,
        le=100
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )