from uuid import uuid4
from langgraph.types import Command
from app.graph.recruitment_graph import recruitment_graph
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app.services.llm_service import generate_job_description


class RecruitmentRequest(BaseModel):
    job_title: str
    experience: str
    skills: list[str] = Field(min_length=1)
    job_type: str


class ApprovalRequest(BaseModel):
    approved: bool
    feedback: str = ""



app = FastAPI(
    title="Agentic AI Recruitment System",
    description="AI-powered recruitment automation platform",
    version="1.0.0"
)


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