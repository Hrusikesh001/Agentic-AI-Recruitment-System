
import os

from dotenv import load_dotenv
from langchain_ollama import ChatOllama

# Load environment variables
load_dotenv()

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "llama3.2:latest"
)

# Initialize local LLM
llm = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0.2
)



def generate_job_description(
    job_title: str,
    experience: str,
    skills: list[str],
    job_type: str,
    revision_feedback: str = ""
) -> str:

    skills_text = ", ".join(skills)

    prompt = f"""
    You are an experienced technical recruiter.

    Generate a professional Job Description.

    Job Title: {job_title}
    Experience: {experience}
    Required Skills: {skills_text}
    Employment Type: {job_type}

    HR Revision Feedback:
    {revision_feedback if revision_feedback else "No revision feedback. Generate the initial Job Description."}

    Instructions:
    - If HR revision feedback is provided, revise the existing
      Job Description according to that feedback.
    - Preserve relevant information from the existing JD.
    - Do not ignore HR instructions.
    - If no revision feedback is provided, generate a new JD.

    Include the following sections:

    1. Job Overview
    2. Roles and Responsibilities
    3. Required Technical Skills
    4. Preferred Skills
    5. Experience and Qualifications

    Keep the language professional and clear.
    Do not invent company-specific information.
    """

    response = llm.invoke(prompt)

    return response.content
