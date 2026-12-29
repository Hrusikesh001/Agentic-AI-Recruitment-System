
import re

from app.database import (
    candidates_collection,
    jobs_collection
)


def normalize_skills(skills):
    """
    Convert skills into a consistent format.

    Example:
    ["Python", "Frontend: React.js, Vue.js"]

    Becomes:
    ["python", "react.js", "vue.js"]
    """

    normalized = set()

    for skill in skills or []:

        # Handle older grouped skill entries.
        skill_parts = str(skill).split(":", 1)

        if len(skill_parts) == 2:
            skill = skill_parts[1]

        # Split grouped skills.
        individual_skills = re.split(
            r"[,;\n]",
            skill
        )

        for item in individual_skills:
            item = item.strip().lower()

            if item:
                normalized.add(item)

    return normalized


def parse_experience_range(requirement):
    """
    Extract minimum and maximum experience.

    Example:
    '1-3 years' -> (1.0, 3.0)
    """

    numbers = re.findall(
        r"\d+(?:\.\d+)?",
        str(requirement)
    )

    if not numbers:
        raise ValueError(
            f"Cannot understand experience requirement: {requirement}"
        )

    minimum = float(numbers[0])

    if len(numbers) >= 2:
        maximum = float(numbers[1])
    else:
        maximum = minimum

    return minimum, maximum


def calculate_candidate_match(candidate, job):
    """
    Calculate a candidate's match score for a job.

    Skills: 70%
    Experience: 30%
    """

    required_skills = normalize_skills(
        job.get("required_skills", [])
    )

    candidate_skills = normalize_skills(
        candidate.get("skills", [])
    )

    # Compare required skills with candidate skills.
    matched_skills = (
        required_skills & candidate_skills
    )

    missing_skills = (
        required_skills - candidate_skills
    )

    # Calculate skill score.
    if required_skills:
        skill_score = (
            len(matched_skills) /
            len(required_skills)
        ) * 70
    else:
        skill_score = 70

    # Extract experience requirement.
    minimum_exp, maximum_exp = (
        parse_experience_range(
            job.get("experience", "")
        )
    )

    candidate_exp = float(
        candidate.get("experience_years", 0)
    )

    # Candidates meeting the minimum get full experience points.
    if candidate_exp >= minimum_exp:
        experience_score = 30
    else:
        experience_score = (
            candidate_exp / minimum_exp
        ) * 30 if minimum_exp > 0 else 30

    final_score = round(
        skill_score + experience_score,
        2
    )

    return {
        "candidate_id": candidate["candidate_id"],
        "full_name": candidate["full_name"],
        "email": candidate["email"],
        "job_id": job["job_id"],

        "match_score": final_score,

        "skill_score": round(skill_score, 2),
        "experience_score": round(
            experience_score, 2
        ),

        "matched_skills": sorted(matched_skills),
        "missing_skills": sorted(missing_skills),

        "candidate_experience": candidate_exp,
        "required_experience": job["experience"]
    }


def rank_candidates_for_job(job_id):
    """
    Find and rank all candidates for a particular job.

    Also save their match scores in MongoDB.
    """

    # Step 1: Find the job.
    job = jobs_collection.find_one(
        {"job_id": job_id}
    )

    if not job:
        raise ValueError(
            f"Job not found: {job_id}"
        )

    # Step 2: Find candidates for this job.
    candidates = candidates_collection.find(
        {"job_id": job_id}
    )

    ranked_candidates = []

    # Step 3: Calculate each candidate's score.
    for candidate in candidates:

        result = calculate_candidate_match(
            candidate,
            job
        )

        ranked_candidates.append(result)

        # Step 4: Save the score in MongoDB.
        candidates_collection.update_one(
            {
                "candidate_id": candidate["candidate_id"]
            },
            {
                "$set": {
                    "match_score": result["match_score"],
                    "application_status": "under_review"
                }
            }
        )

    # Step 5: Sort candidates by highest score.
    ranked_candidates.sort(
        key=lambda item: item["match_score"],
        reverse=True
    )

    return ranked_candidates
