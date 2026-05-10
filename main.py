"""
main.py — The top-level orchestrator.

This is the only file you need to run. It calls each phase in order:
  1. Load JD
  2. Parse JD into structured requirements
  3. Load all resumes from data/resumes/
  4. Parse each resume into a CandidateProfile
  5. Score each candidate against the JD
  6. Rank and export the shortlist report
  7. (Interactive) Allow HR overrides
"""

import os
from dotenv import load_dotenv
load_dotenv()  # Must be first — sets env vars before any LangChain import

from langchain_community.document_loaders import PyPDFLoader
from agents.jd_parser import parse_job_description
from agents.resume_parser import parse_resume
from agents.scorer import score_candidate
from agents.ranker import rank_and_report
from utils.loader import load_all_resumes
from utils.audit_log import apply_hr_override

def run_pipeline():
    print("=" * 60)
    print("  HR RESUME SHORTLISTING AGENT")
    print("=" * 60)

    # ── Step 1: Load Job Description ──────────────────────────────
    print("\n[1/5] Loading Job Description...")
    jd_path = "data/job_description.txt"   # or jd.pdf

    if jd_path.endswith(".pdf"):
        from langchain_community.document_loaders import PyPDFLoader
        loader = PyPDFLoader(jd_path)
        pages = loader.load()
        jd_text = " ".join([p.page_content for p in pages])

    else:
        with open(jd_path, "r", encoding="utf-8", errors="ignore") as f:
            jd_text = f.read()

    # ── Step 2: Parse JD ──────────────────────────────────────────
    print("[2/5] Parsing Job Description with LLM...")
    jd_requirements = parse_job_description(jd_raw)
    print(f"   Role: {jd_requirements.job_title}")
    print(f"   Required skills identified: {len(jd_requirements.required_skills)}")
    print(f"   Min experience: {jd_requirements.min_experience_years} years")

    # ── Step 3: Load Resumes ──────────────────────────────────────
    print("\n[3/5] Loading resumes from data/resumes/...")
    resumes_raw = load_all_resumes("data/resumes")
    print(f"   Found {len(resumes_raw)} resume(s)")

    # ── Step 4: Parse Each Resume ─────────────────────────────────
    print("\n[4/5] Parsing candidate profiles...")
    candidate_profiles = []
    for filename, text in resumes_raw.items():
        print(f"   Parsing: {filename}")
        profile = parse_resume(text, filename)
        candidate_profiles.append(profile)
        print(f"     → {profile.full_name} | {profile.total_experience_years} yrs exp")

    # ── Step 5: Score Each Candidate ─────────────────────────────
    print("\n[5/5] Scoring candidates against JD rubric...")
    scores = []
    for profile in candidate_profiles:
        print(f"    Scoring: {profile.full_name}")
        score = score_candidate(jd_requirements, profile)
        scores.append(score)
        print(f"     → Total Score: {score.weighted_total}/10 | {score.recommendation}")

    # ── Step 6: Rank and Generate Report ─────────────────────────
    print("\n Generating shortlist report...")
    ranked = rank_and_report(scores, "output/shortlist_report.json")

    # Print quick summary to console
    print("\n" + "=" * 60)
    print("  FINAL SHORTLIST RANKING")
    print("=" * 60)
    for i, s in enumerate(ranked, 1):
        print(f"  #{i}  {s.candidate_name:<25} {s.weighted_total:>5}/10  {s.recommendation}")
    print("=" * 60)

    # ── Step 7: Human-in-the-Loop (Interactive Override) ─────────
    print("\n Would you like to override any candidate score? (y/n): ", end="")
    if input().strip().lower() == "y":
        print("Enter candidate name: ", end="")
        name = input().strip()
        
        # Find the candidate in ranked list
        target = next((s for s in ranked if s.candidate_name.lower() == name.lower()), None)
        if not target:
            print(f"   Candidate '{name}' not found.")
        else:
            print("Enter dimension to override (skills_match / experience_relevance / "
                  "education_certs / project_portfolio / communication_quality): ", end="")
            dimension = input().strip()
            
            print("Enter new score (0-10): ", end="")
            new_score = float(input().strip())
            
            print("Enter reason for override: ", end="")
            reason = input().strip()
            
            target = apply_hr_override(target, dimension, new_score, reason)
            print(f"  New weighted total for {name}: {target.weighted_total}/10")
            
            # Re-generate report with override applied
            rank_and_report(ranked, "output/shortlist_report.json")

    print("\n Pipeline complete! Check output/shortlist_report.json")


if __name__ == "__main__":
    run_pipeline()