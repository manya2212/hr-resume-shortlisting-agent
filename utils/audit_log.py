import json
import os
from datetime import datetime
from pathlib import Path
from models.schemas import CandidateScore

AUDIT_LOG_PATH = "output/audit_log.json"

def load_audit_log() -> list:
    """Reads existing audit log or returns empty list."""
    if not Path(AUDIT_LOG_PATH).exists():
        return []
    with open(AUDIT_LOG_PATH, "r") as f:
        return json.load(f)

def log_override(
    candidate_name: str,
    dimension: str,
    original_score: float,
    new_score: float,
    reason: str,
    reviewer: str = "HR"
) -> None:
    """
    Appends an override record to the audit log.
    This satisfies the 'Human-in-the-Loop Hook' requirement and
    creates an audit trail for compliance purposes.
    """
    log = load_audit_log()
    log.append({
        "timestamp": datetime.now().isoformat(),
        "reviewer": reviewer,
        "candidate_name": candidate_name,
        "dimension_overridden": dimension,
        "original_score": original_score,
        "new_score": new_score,
        "reason": reason
    })
    Path(AUDIT_LOG_PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(AUDIT_LOG_PATH, "w") as f:
        json.dump(log, f, indent=2)
    print(f"  📝 Override logged for {candidate_name} → {dimension}")

def apply_hr_override(
    score: CandidateScore,
    dimension: str,
    new_score: float,
    reason: str,
    reviewer: str = "HR"
) -> CandidateScore:
    """
    Applies an HR score override to a CandidateScore object and
    logs the change. Recomputes the weighted total after the change.
    """
    dimension_map = {
        "skills_match": score.skills_match,
        "experience_relevance": score.experience_relevance,
        "education_certs": score.education_certs,
        "project_portfolio": score.project_portfolio,
        "communication_quality": score.communication_quality
    }
    
    if dimension not in dimension_map:
        raise ValueError(f"Unknown dimension: {dimension}")

    original_score = dimension_map[dimension].score
    dimension_map[dimension].score = new_score
    dimension_map[dimension].justification += f" [HR Override: {reason}]"

    # Log before recomputing
    log_override(score.candidate_name, dimension, original_score, new_score, reason, reviewer)
    
    # Recompute weighted total and recommendation with new score
    score.compute_weighted_total()
    score.hr_override = f"{dimension}: {original_score}→{new_score} by {reviewer}"

    return score