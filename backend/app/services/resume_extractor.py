
import json
import re

from pydantic import BaseModel, Field

from app.services.llm_service import llm


class ResumeDetails(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None

    skills: list[str] = Field(default_factory=list)

    experience_years: float | None = Field(
        default=None,
        ge=0
    )

    education: str | None = None
    summary: str | None = None


def extract_candidate_details(resume_text: str) -> ResumeDetails:
    """
    Use Ollama to extract structured candidate information
    from raw resume text.
    """

    prompt = f"""
    You are an expert resume information extraction system.

    Extract candidate information from the resume below.

    Return ONLY valid JSON with these exact fields:

    {{
        "full_name": "Candidate name or null",
        "email": "Email or null",
        "phone": "Phone number or null",
        "skills": ["skill1", "skill2"],
        "experience_years": 2,
        "education": "Education details or null",
        "summary": "Short professional summary or null"
    }}

    Important rules: 
    1. Extract only information present in the resume.
    2. Do not invent or assume any information.
    3. If information is missing, return null.
    4. If experience is not mentioned, return null.
    5. Skills must be a flat JSON array.
    6. Each skill must be a separate array element.
    7. Do not group skills under categories like Frontend,
       Backend, Programming, Databases, or Tools.
    8. Split comma-separated skills into individual elements.
    9. Return JSON only. Do not include Markdown.

    Resume text:
    {resume_text}
    """

    response = llm.invoke(prompt)

    response_text = response.content.strip()

    # Remove Markdown code fences if the LLM adds them.
    response_text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        response_text,
        flags=re.IGNORECASE
    )

    # Extract the JSON object.
    json_match = re.search(
        r"\{.*\}",
        response_text,
        flags=re.DOTALL
    )

    if not json_match:
        raise ValueError(
            "Ollama did not return valid JSON."
        )

    extracted_data = json.loads(json_match.group())

    # Convert string "null" into actual None.
    for key, value in extracted_data.items():
        if isinstance(value, str) and value.strip().lower() == "null":
            extracted_data[key] = None

    # Validate the extracted information.
    return ResumeDetails.model_validate(extracted_data)


