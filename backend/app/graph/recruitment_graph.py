
from typing import TypedDict, Optional
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import MemorySaver

from app.services.llm_service import generate_job_description


class RecruitmentState(TypedDict):
    job_title: str
    experience: str
    skills: list[str]
    job_type: str
    job_description: str
    approval_status: Optional[str]
    hr_feedback: Optional[str]
    is_posted: bool

    # New fields
    job_id: Optional[str]
    posting_status: Optional[str]



# Node 1: Generate the initial Job Description
def generate_jd_node(state: RecruitmentState):

    jd = generate_job_description(
        job_title=state["job_title"],
        experience=state["experience"],
        skills=state["skills"],
        job_type=state["job_type"]
    )

    return {
        "job_description": jd,
        "approval_status": None,
        "hr_feedback": None,
        "is_posted": False
    }


# Node 2: Wait for HR approval
def hr_approval_node(state: RecruitmentState):

    decision = interrupt({
        "message": "Please review and approve the Job Description.",
        "job_description": state["job_description"]
    })

    return {
        "approval_status": (
            "approved" if decision["approved"] else "rejected"
        ),
        "hr_feedback": decision.get("feedback", "")
    }


# Node 3: Revise the Job Description
def revise_jd_node(state: RecruitmentState):

    feedback = state.get("hr_feedback") or ""

    revision_request = (
        f"Revise the existing Job Description using this HR feedback: "
        f"{feedback}\n\n"
        f"Existing Job Description:\n{state['job_description']}"
    )

    revised_jd = generate_job_description(
        job_title=state["job_title"],
        experience=state["experience"],
        skills=state["skills"],
        job_type=state["job_type"],
        revision_feedback=revision_request
    )

    return {
        "job_description": revised_jd,
        "approval_status": None,
        "hr_feedback": None
    }


# Node 4: Post the approved Job Description
def post_jd_node(state: RecruitmentState):

    # Generate a unique Job ID
    job_id = f"JOB-{uuid4().hex[:8].upper()}"

    # Simulate publishing the job
    print("\n========== JOB POSTED ==========")
    print(f"Job ID: {job_id}")
    print(f"Job Title: {state['job_title']}")
    print("Posting Status: Posted")
    print("================================\n")

    return {
        "job_id": job_id,
        "posting_status": "posted",
        "is_posted": True
    }




# Conditional routing after HR approval
def route_after_approval(state: RecruitmentState):

    if state["approval_status"] == "approved":
        return "post_jd"

    return "revise_jd"


# Build the LangGraph workflow
def build_recruitment_graph():

    workflow = StateGraph(RecruitmentState)

    # Register nodes
    workflow.add_node("generate_jd", generate_jd_node)
    workflow.add_node("hr_approval", hr_approval_node)
    workflow.add_node("revise_jd", revise_jd_node)
    workflow.add_node("post_jd", post_jd_node)

    # Connect nodes
    workflow.add_edge(START, "generate_jd")
    workflow.add_edge("generate_jd", "hr_approval")

    # Conditional routing
    workflow.add_conditional_edges(
        "hr_approval",
        route_after_approval,
        {
            "post_jd": "post_jd",
            "revise_jd": "revise_jd"
        }
    )

    # Revisions must go back for HR approval
    workflow.add_edge("revise_jd", "hr_approval")

    workflow.add_edge("post_jd", END)

    # Save workflow state during interruptions
    memory = MemorySaver()

    return workflow.compile(checkpointer=memory)


recruitment_graph = build_recruitment_graph()
