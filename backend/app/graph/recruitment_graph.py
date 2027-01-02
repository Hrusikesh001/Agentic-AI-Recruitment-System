
from typing import TypedDict, Optional
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import MemorySaver
from app.services.llm_service import generate_job_description
from datetime import datetime, timezone
from app.database import jobs_collection
from app.services.matching_service import rank_candidates_for_job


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

    # Application monitoring information
    application_count: int
    minimum_applications: int
    monitoring_attempt: int
    max_monitoring_attempts: int

    shortlisted_candidates: list[dict]
    shortlisting_status: Optional[str]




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



# Node 4: Post and save the approved Job Description
def post_jd_node(state: RecruitmentState):

    # Reuse an existing Job ID if available.
    job_id = state.get("job_id") or (
        f"JOB-{uuid4().hex[:8].upper()}"
    )

    # Prepare the job document for MongoDB.
    job_document = {
        "job_id": job_id,
        "job_title": state["job_title"],
        "job_description": state["job_description"],
        "required_skills": state["skills"],
        "experience": state["experience"],
        "job_type": state["job_type"],
        "approval_status": "approved",
        "posting_status": "posted",
        "is_posted": True,
        "created_at": datetime.now(timezone.utc)
    }

    # Save or update the job in MongoDB.
    jobs_collection.update_one(
        {"job_id": job_id},
        {"$set": job_document},
        upsert=True
    )

    print("\n========== JOB POSTED ==========")
    print(f"Job ID: {job_id}")
    print(f"Job Title: {state['job_title']}")
    print("Posting Status: Posted")
    print("MongoDB Status: Saved")
    print("================================\n")

    return {
        "job_id": job_id,
        "posting_status": "posted",
        "is_posted": True
    }




# Node 5: Wait for applications

# Node 5: Initial 7-day waiting period
def wait_for_applications_node(state: RecruitmentState):

    print("Waiting period started: 7 days.")

    return {
        "monitoring_attempt": state["monitoring_attempt"] + 1
    }



# Node 6: Monitor applications

# Node 6: Monitor applications
def monitor_applications_node(state: RecruitmentState):

    # Simulated application data for testing
    if state["monitoring_attempt"] == 1:
        received_applications = 6
    else:
        received_applications = 12

    print(f"Applications received: {received_applications}")

    return {
        "application_count": received_applications
    }



# Node 7: Check application count
def check_application_count(state: RecruitmentState):

    if state["application_count"] >= state["minimum_applications"]:
        print("Enough applications received.")
        return "shortlist_candidates"

    if state["monitoring_attempt"] >= 3:
        print("Maximum monitoring attempts reached.")
        return "shortlist_candidates"

    print("Not enough applications received.")
    return "modify_jd"



# Node 8: Modify JD when applications are insufficient
def modify_jd_node(state: RecruitmentState):

    modification_request = f"""
    You are an experienced technical recruiter.

    The current job posting has received insufficient applications.

    Job Title: {state["job_title"]}

    Current Job Description:
    {state["job_description"]}

    Applications Received: {state["application_count"]}
    Minimum Applications Required: {state["minimum_applications"]}

    Your task:
    Improve the existing Job Description to attract
    more suitable candidates.

    Consider:
    1. Improving the job overview.
    2. Making responsibilities clearer.
    3. Reviewing required technical skills.
    4. Adding relevant preferred skills.
    5. Making the description more attractive to candidates.

    Do not invent company information.
    Keep the Job Description professional.
    """

    modified_jd = generate_job_description(
        job_title=state["job_title"],
        experience=state["experience"],
        skills=state["skills"],
        job_type=state["job_type"],
        revision_feedback=modification_request
    )

    print("Job Description modified successfully.")

    return {
        "job_description": modified_jd,
        "application_count": 0
    }


# Node 9: Wait 48 hours after modifying the JD

# Node 9: Wait 48 hours after modifying the JD
def wait_48_hours_node(state: RecruitmentState):

    print("JD modified successfully.")
    print("Waiting period started: 48 hours.")

    return {
        "monitoring_attempt": state["monitoring_attempt"] + 1
    }



# Node 10: Candidate shortlisting
def shortlist_candidates_node(state: RecruitmentState):

    print("\n========== CANDIDATE SHORTLISTING ==========")

    print("Enough applications received.")
    print("Analyzing and ranking candidates...")

    job_id = state.get("job_id")

    if not job_id:
        raise ValueError(
            "Job ID is missing. Cannot shortlist candidates."
        )

    # Run the candidate matching service.
    ranked_candidates = rank_candidates_for_job(job_id)

    if not ranked_candidates:
        print("No candidates found for this job.")

        return {
            "shortlisted_candidates": [],
            "shortlisting_status": "no_candidates"
        }

    print("\nCandidate Ranking:")

    for rank, candidate in enumerate(
        ranked_candidates, start=1
    ):

        print(f"\nRank: {rank}")
        print(f"Name: {candidate['full_name']}")
        print(f"Match Score: {candidate['match_score']}%")
        print(f"Matched Skills: {candidate['matched_skills']}")
        print(f"Missing Skills: {candidate['missing_skills']}")

    print("\n============================================")

    return {
        "shortlisted_candidates": ranked_candidates,
        "shortlisting_status": "completed"
    }




# Conditional routing after HR approval
def route_after_approval(state: RecruitmentState):

    if state["approval_status"] == "approved":
        return "post_jd"

    return "revise_jd"


# Build the LangGraph workflow

# Build the LangGraph workflow
def build_recruitment_graph():

    workflow = StateGraph(RecruitmentState)

    # Register all nodes
    workflow.add_node("generate_jd", generate_jd_node)
    workflow.add_node("hr_approval", hr_approval_node)
    workflow.add_node("revise_jd", revise_jd_node)
    workflow.add_node("post_jd", post_jd_node)

    workflow.add_node(
        "wait_for_applications",
        wait_for_applications_node
    )
    workflow.add_node(
        "monitor_applications",
        monitor_applications_node
    )
    workflow.add_node(
        "modify_jd",
        modify_jd_node
    )
    workflow.add_node(
        "wait_48_hours",
        wait_48_hours_node
    )
    workflow.add_node(
        "shortlist_candidates",
        shortlist_candidates_node
    )

    # Initial workflow
    workflow.add_edge(START, "generate_jd")
    workflow.add_edge("generate_jd", "hr_approval")

    # HR approval routing
    workflow.add_conditional_edges(
        "hr_approval",
        route_after_approval,
        {
            "post_jd": "post_jd",
            "revise_jd": "revise_jd"
        }
    )

    workflow.add_edge("revise_jd", "hr_approval")

    # After posting, begin application monitoring
    workflow.add_edge("post_jd", "wait_for_applications")

    workflow.add_edge(
        "wait_for_applications",
        "monitor_applications"
    )

    # Check application count
    workflow.add_conditional_edges(
        "monitor_applications",
        check_application_count,
        {
            "shortlist_candidates": "shortlist_candidates",
            "modify_jd": "modify_jd"
        }
    )

    # Insufficient applications loop
    workflow.add_edge("modify_jd", "wait_48_hours")
    workflow.add_edge("wait_48_hours", "monitor_applications")

    # End after shortlisting stage
    workflow.add_edge("shortlist_candidates", END)

    # Checkpointing
    memory = MemorySaver()

    return workflow.compile(checkpointer=memory)


recruitment_graph = build_recruitment_graph()
