import json
from datetime import datetime
from pathlib import Path
from models.schemas import CandidateScore

def rank_and_report(
    scores: list[CandidateScore],
    output_path: str = "output/shortlist_report.json"
) -> list[CandidateScore]:
    """
    Sorts candidates by weighted_total (descending) and writes a 
    structured JSON report.
    
    Why JSON first? It's the most flexible output — you can later feed 
    it into ReportLab for PDF or Jinja2 for HTML. Always generate JSON
    as your canonical output and derive other formats from it.
    """
    # Sort descending by weighted total score
    ranked = sorted(scores, key=lambda s: s.weighted_total or 0, reverse=True)

    # Build the report dictionary
    report = {
        "generated_at": datetime.now().isoformat(),
        "total_candidates": len(ranked),
        "shortlist": []
    }

    for rank, candidate in enumerate(ranked, start=1):
        report["shortlist"].append({
            "rank": rank,
            "name": candidate.candidate_name,
            "recommendation": candidate.recommendation,
            "weighted_total": candidate.weighted_total,
            "dimension_scores": {
                "skills_match": {
                    "score": candidate.skills_match.score,
                    "justification": candidate.skills_match.justification,
                    "weight": "30%"
                },
                "experience_relevance": {
                    "score": candidate.experience_relevance.score,
                    "justification": candidate.experience_relevance.justification,
                    "weight": "25%"
                },
                "education_certs": {
                    "score": candidate.education_certs.score,
                    "justification": candidate.education_certs.justification,
                    "weight": "15%"
                },
                "project_portfolio": {
                    "score": candidate.project_portfolio.score,
                    "justification": candidate.project_portfolio.justification,
                    "weight": "20%"
                },
                "communication_quality": {
                    "score": candidate.communication_quality.score,
                    "justification": candidate.communication_quality.justification,
                    "weight": "10%"
                }
            },
            "hr_override": candidate.hr_override
        })

    # Ensure output directory exists
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Write the report
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Report saved → {output_path}")
    return ranked