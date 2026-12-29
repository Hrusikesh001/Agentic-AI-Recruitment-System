from app.database import candidates_collection
from pathlib import Path
from fastapi import UploadFile, File, Form
from app.models.candidate import Candidate
from uuid import uuid4
from langgraph.types import Command
from app.graph.recruitment_graph import recruitment_graph
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.services.llm_service import generate_job_description
from app.services.resume_parser import extract_resume_text
from app.services.resume_extractor import extract_candidate_details


app = FastAPI(
    title="Agentic AI Recruitment System",
    description="AI-powered recruitment automation platform",
    version="1.0.0"
)

# Resume upload configuration
BACKEND_DIR = Path(__file__).resolve().parent.parent

RESUME_UPLOAD_DIR = BACKEND_DIR / "uploads" / "resumes"

MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB


@app.post("/candidates/apply")

async def apply_for_job(
    job_id: str = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    skills: str = Form(""),
    experience_years: float = Form(0),
    resume: UploadFile = File(...)
):
    try:
        # 1. Validate the resume extension
        original_filename = resume.filename or ""
        file_extension = Path(original_filename).suffix.lower()

        if file_extension not in [".pdf", ".docx"]:
            raise HTTPException(
                status_code=400,
                detail="Only PDF and DOCX resumes are allowed."
            )

        # 2. Read the uploaded file (with a 5 MB limit)
        file_content = await resume.read(MAX_RESUME_SIZE + 1)

        if len(file_content) > MAX_RESUME_SIZE:
            raise HTTPException(
                status_code=400,
                detail="Resume size must not exceed 5 MB."
            )

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded resume is empty."
            )

        # 3. Check the file signature
        if file_extension == ".pdf":
            valid_file = file_content.startswith(b"%PDF-")
        else:
            valid_file = file_content.startswith(b"PK\x03\x04")

        if not valid_file:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file does not match its extension."
            )

        # 4. Create the upload directory
        RESUME_UPLOAD_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        # 5. Generate a unique filename
        stored_filename = f"{uuid4().hex}{file_extension}"
        file_path = RESUME_UPLOAD_DIR / stored_filename

        # 6. Save the resume
        file_path.write_bytes(file_content)

        # 7. Extract readable text from the resume
        resume_text = extract_resume_text(str(file_path))

        # 8. Extract structured information using Ollama
        extracted_details = extract_candidate_details(resume_text)

        print("Resume extraction completed successfully.")

        # 9. Prepare skills from the application form
        form_skills = [
            skill.strip()
            for skill in skills.split(",")
            if skill.strip()
        ]

        # Combine form skills and resume skills without duplicates
        combined_skills = list(dict.fromkeys(
            form_skills + extracted_details.skills
        ))

        # 10. Use form values first, then resume values as fallback
        final_phone = phone.strip() or extracted_details.phone

        final_experience = (
            experience_years
            if experience_years > 0
            else extracted_details.experience_years or 0
        )

        # 11. Create the candidate record
        candidate = Candidate(
            job_id=job_id,

            # Application form is the source of truth
            full_name=full_name,
            email=email,
            phone=final_phone,

            # Enriched using resume extraction
            skills=combined_skills,
            experience_years=final_experience,
            education=extracted_details.education,
            summary=extracted_details.summary,

            resume_filename=original_filename,
            resume_path=str(
                Path("uploads") / "resumes" / stored_filename
            )
        )

        # 12. Save candidate information in MongoDB
        candidate_data = candidate.model_dump(mode="python")

        result = candidates_collection.insert_one(candidate_data)

        print(
            f"Candidate saved with MongoDB ID: {result.inserted_id}"
        )

        # 13. Return candidate information
        return {
            "success": True,
            "message": "Candidate application received, resume analyzed, and information saved in MongoDB.",
            "mongodb_id": str(result.inserted_id),
            "extracted_resume_details": extracted_details.model_dump(mode="json"),
            "candidate": candidate.model_dump(mode="json")
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Candidate application failed: {str(e)}"
        )

    finally:
        await resume.close()



class RecruitmentRequest(BaseModel):
    job_title: str
    experience: str
    skills: list[str] = Field(min_length=1)
    job_type: str


class ApprovalRequest(BaseModel):
    approved: bool
    feedback: str = ""






class JDRequest(BaseModel):
    job_title: str
    experience: str
    skills: list[str] = Field(min_length=1)
    job_type: str


@app.get("/")
def home():
    return {
        "message": "Welcome to Agentic AI Recruitment System",
        "status": "Running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/generate-jd")
def generate_jd(request: JDRequest):

    try:
        jd = generate_job_description(
            job_title=request.job_title,
            experience=request.experience,
            skills=request.skills,
            job_type=request.job_type
        )

        return {
            "success": True,
            "job_description": jd
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"JD generation failed: {str(e)}"
        )


@app.post("/recruitment/start")
def start_recruitment(request: RecruitmentRequest):

    # Generate a unique ID for this recruitment process
    thread_id = str(uuid4())

    # LangGraph uses this ID to identify the workflow state
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    # Initial data given to the LangGraph workflow
    initial_state = {
        "job_title": request.job_title,
        "experience": request.experience,
        "skills": request.skills,
        "job_type": request.job_type,
        "job_description": "",
        "approval_status": None,
        "hr_feedback": None,
        "is_posted": False,
        "job_id": "",
        "posting_status": "",
        "application_count": 0,
        "minimum_applications": 10,
        "monitoring_attempt": 0,
        "max_monitoring_attempts": 3
    }

    try:
        # Start executing the recruitment workflow
        result = recruitment_graph.invoke(
            initial_state,
            config=config
        )

        # Check whether LangGraph paused for HR approval
        if result.get("__interrupt__"):

            return {
                "status": "awaiting_approval",
                "thread_id": thread_id,
                "job_description": result["job_description"]
            }

        return result

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Recruitment workflow failed: {str(e)}"
        )

@app.post("/recruitment/approval/{thread_id}")
def approve_recruitment(
    thread_id: str,
    request: ApprovalRequest
):

    # Use the same thread ID to access the paused workflow
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:
        # Resume the paused LangGraph workflow
        result = recruitment_graph.invoke(
            Command(
                resume={
                    "approved": request.approved,
                    "feedback": request.feedback
                }
            ),
            config=config
        )

        # If HR rejected the JD, the graph revises it
        # and pauses again for another approval.
        if result.get("__interrupt__"):

            return {
                "status": "awaiting_approval",
                "message": "Revised JD is ready for HR approval.",
                "thread_id": thread_id,
                "job_description": result["job_description"]
            }

        return {
            "status": "completed",
            "approval_status": result["approval_status"],
            "is_posted": result["is_posted"],
            "job_id": result["job_id"],
            "posting_status": result["posting_status"],
            "job_description": result["job_description"]
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Approval process failed: {str(e)}"
        )