"""
api.py — FastAPI backend for the HR Resume Shortlisting Agent.

Place this file in your project ROOT (same level as main.py).

How it works:
- Exposes your existing agent functions as HTTP endpoints
- Handles file uploads from the React frontend
- Runs the pipeline in a background thread so the UI stays responsive
- Returns results as JSON which React renders as a nice table

Run it with:
    uvicorn api:app --reload --port 8000
"""

import os
import uuid
import shutil
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from dotenv import load_dotenv
load_dotenv()

# ── Import your existing agent modules (unchanged) ────────────────────────────
from agents.jd_parser import parse_job_description
from agents.resume_parser import parse_resume
from agents.scorer import score_candidate
from agents.ranker import rank_and_report
from utils.loader import load_resume_text
from utils.audit_log import apply_hr_override

# ── App Setup ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="HR Resume Shortlisting Agent API",
    description="AI-powered candidate screening and ranking",
    version="1.0.0"
)

# CORS middleware is CRITICAL — without this, your React app (running on
# localhost:5173) will be blocked from calling this API (on localhost:8000)
# because browsers enforce a "same-origin policy" by default.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-Memory Session State ───────────────────────────────────────────────────
# For a prototype, we store pipeline state in memory. In production this
# would go in Redis or a database.
# Structure: { session_id: { status, jd_path, resume_paths, results, error } }
sessions: dict = {}

UPLOAD_DIR = Path("temp_uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# ── Request/Response Models ───────────────────────────────────────────────────
class OverrideRequest(BaseModel):
    session_id: str
    candidate_name: str
    dimension: str          # e.g. "skills_match"
    new_score: float        # 0-10
    reason: str
    reviewer: str = "HR"

class PipelineRequest(BaseModel):
    session_id: str

# ── Helper: Run Pipeline in Background Thread ─────────────────────────────────
def run_pipeline_background(session_id: str, jd_path: str, resume_paths: list[str]):
    """
    This runs the full agent pipeline in a background thread.
    Why a thread? Because scoring 5 resumes might take 30-60 seconds
    (multiple LLM calls). If we ran this synchronously, the HTTP request
    would just hang. Instead we:
    1. Return immediately with { status: "processing" }
    2. Run the pipeline in background
    3. React polls /api/status until it sees { status: "complete" }
    """
    try:
        sessions[session_id]["status"] = "parsing_jd"

        # Step 1: Parse JD
        with open(jd_path, "r", encoding="utf-8") as f:
            jd_text = f.read()
        jd_requirements = parse_job_description(jd_text)
        sessions[session_id]["jd_title"] = jd_requirements.job_title

        sessions[session_id]["status"] = "parsing_resumes"

        # Step 2: Parse all resumes
        candidate_profiles = []
        for resume_path in resume_paths:
            filename = Path(resume_path).name
            resume_text = load_resume_text(resume_path)
            profile = parse_resume(resume_text, filename)
            candidate_profiles.append(profile)

        sessions[session_id]["status"] = "scoring"
        sessions[session_id]["total"] = len(candidate_profiles)
        sessions[session_id]["scored"] = 0

        # Step 3: Score each candidate
        scores = []
        for profile in candidate_profiles:
            score = score_candidate(jd_requirements, profile)
            scores.append(score)
            sessions[session_id]["scored"] += 1

        sessions[session_id]["status"] = "ranking"

        # Step 4: Rank and generate report
        output_path = f"output/shortlist_{session_id}.json"
        ranked = rank_and_report(scores, output_path)

        # Step 5: Serialize results for the API response
        # Pydantic objects aren't directly JSON-serializable, so we convert
        results = []
        for i, s in enumerate(ranked, 1):
            results.append({
                "rank": i,
                "name": s.candidate_name,
                "recommendation": s.recommendation,
                "weighted_total": s.weighted_total,
                "dimension_scores": {
                    "skills_match": {
                        "score": s.skills_match.score,
                        "justification": s.skills_match.justification,
                        "weight": "30%"
                    },
                    "experience_relevance": {
                        "score": s.experience_relevance.score,
                        "justification": s.experience_relevance.justification,
                        "weight": "25%"
                    },
                    "education_certs": {
                        "score": s.education_certs.score,
                        "justification": s.education_certs.justification,
                        "weight": "15%"
                    },
                    "project_portfolio": {
                        "score": s.project_portfolio.score,
                        "justification": s.project_portfolio.justification,
                        "weight": "20%"
                    },
                    "communication_quality": {
                        "score": s.communication_quality.score,
                        "justification": s.communication_quality.justification,
                        "weight": "10%"
                    }
                },
                "hr_override": s.hr_override
            })

        # Store scores objects for override capability
        sessions[session_id]["scores_objects"] = scores
        sessions[session_id]["results"] = results
        sessions[session_id]["status"] = "complete"
        sessions[session_id]["completed_at"] = datetime.now().isoformat()

    except Exception as e:
        # If anything fails, store the error so the frontend can display it
        sessions[session_id]["status"] = "error"
        sessions[session_id]["error"] = str(e)
        import traceback
        sessions[session_id]["traceback"] = traceback.format_exc()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health_check():
    """Simple ping to confirm the API is running."""
    return {"status": "ok", "message": "HR Shortlisting Agent API is running"}


@app.post("/api/session/new")
def create_session():
    """
    Creates a new screening session and returns a unique session_id.
    React will use this ID in all subsequent calls so multiple HR users
    could theoretically run parallel pipelines without collision.
    """
    session_id = str(uuid.uuid4())[:8]  # Short 8-char ID for readability
    sessions[session_id] = {
        "status": "idle",
        "jd_path": None,
        "resume_paths": [],
        "results": None,
        "error": None,
        "created_at": datetime.now().isoformat()
    }
    return {"session_id": session_id}


@app.post("/api/upload/jd/{session_id}")
async def upload_jd(session_id: str, file: UploadFile = File(...)):
    """
    Accepts the Job Description as a .txt or .pdf file upload.
    Saves it to temp_uploads/ and records the path in session state.
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    # Only accept .txt or .pdf for JDs
    allowed = {".txt", ".pdf"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=400, detail="JD must be a .txt or .pdf file")

    save_path = UPLOAD_DIR / f"{session_id}_jd{suffix}"
    with open(save_path, "wb") as f:
        content = await file.read()
        f.write(content)

    sessions[session_id]["jd_path"] = str(save_path)
    return {"message": f"JD '{file.filename}' uploaded successfully", "path": str(save_path)}


@app.post("/api/upload/resumes/{session_id}")
async def upload_resumes(session_id: str, files: list[UploadFile] = File(...)):
    """
    Accepts multiple resume files (PDF or DOCX) in a single request.
    React's file input with `multiple` attribute sends them all at once.
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    saved = []
    for file in files:
        suffix = Path(file.filename).suffix.lower()
        if suffix not in {".pdf", ".docx"}:
            continue  # silently skip unsupported formats

        # Prefix with session_id so files from different sessions don't collide
        save_path = UPLOAD_DIR / f"{session_id}_{file.filename}"
        with open(save_path, "wb") as f:
            content = await file.read()
            f.write(content)
        saved.append(str(save_path))

    sessions[session_id]["resume_paths"] = (
        sessions[session_id].get("resume_paths", []) + saved
    )

    return {
        "message": f"{len(saved)} resume(s) uploaded",
        "files": [Path(p).name for p in saved]
    }


@app.post("/api/run-pipeline")
def run_pipeline(request: PipelineRequest):
    """
    Triggers the full agent pipeline in a background thread.
    Returns immediately with { status: "processing" } — React then
    polls /api/status to track progress.
    """
    session_id = request.session_id

    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = sessions[session_id]

    if not session.get("jd_path"):
        raise HTTPException(status_code=400, detail="No JD uploaded yet")

    if not session.get("resume_paths"):
        raise HTTPException(status_code=400, detail="No resumes uploaded yet")

    if session["status"] in ["parsing_jd", "parsing_resumes", "scoring", "ranking"]:
        raise HTTPException(status_code=400, detail="Pipeline already running")

    # Launch the pipeline in a background thread
    # This is what keeps the API responsive while LLM calls are happening
    thread = threading.Thread(
        target=run_pipeline_background,
        args=(session_id, session["jd_path"], session["resume_paths"]),
        daemon=True
    )
    thread.start()

    sessions[session_id]["status"] = "parsing_jd"
    return {"status": "processing", "session_id": session_id}


@app.get("/api/status/{session_id}")
def get_status(session_id: str):
    """
    React polls this endpoint every 2 seconds while the pipeline runs.
    Returns the current status and progress counts.
    
    Possible statuses:
    idle → parsing_jd → parsing_resumes → scoring → ranking → complete | error
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    session = sessions[session_id]
    return {
        "status": session["status"],
        "jd_title": session.get("jd_title"),
        "total": session.get("total", 0),
        "scored": session.get("scored", 0),
        "error": session.get("error"),
        "results": session.get("results") if session["status"] == "complete" else None
    }


@app.post("/api/override")
def override_score(request: OverrideRequest):
    """
    Applies an HR override to a candidate's score for a specific dimension.
    Recomputes the weighted total and logs the change to the audit trail.
    """
    session_id = request.session_id

    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    scores_objects = sessions[session_id].get("scores_objects", [])

    # Find the candidate's score object
    target = next(
        (s for s in scores_objects if s.candidate_name.lower() == request.candidate_name.lower()),
        None
    )
    if not target:
        raise HTTPException(status_code=404, detail=f"Candidate '{request.candidate_name}' not found")

    # Apply override using your existing utility function
    updated = apply_hr_override(
        target,
        request.dimension,
        request.new_score,
        request.reason,
        request.reviewer
    )

    # Re-rank and refresh the results in session
    ranked = sorted(scores_objects, key=lambda s: s.weighted_total or 0, reverse=True)
    results = []
    for i, s in enumerate(ranked, 1):
        results.append({
            "rank": i,
            "name": s.candidate_name,
            "recommendation": s.recommendation,
            "weighted_total": s.weighted_total,
            "dimension_scores": {
                dim: {
                    "score": getattr(s, dim).score,
                    "justification": getattr(s, dim).justification,
                    "weight": w
                }
                for dim, w in [
                    ("skills_match", "30%"),
                    ("experience_relevance", "25%"),
                    ("education_certs", "15%"),
                    ("project_portfolio", "20%"),
                    ("communication_quality", "10%")
                ]
            },
            "hr_override": s.hr_override
        })

    sessions[session_id]["results"] = results
    return {"message": "Override applied", "results": results}


@app.delete("/api/session/{session_id}")
def cleanup_session(session_id: str):
    """Cleans up temp files and session data when the user is done."""
    if session_id in sessions:
        # Remove uploaded temp files
        for path in sessions[session_id].get("resume_paths", []):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        jd_path = sessions[session_id].get("jd_path")
        if jd_path:
            try:
                os.remove(jd_path)
            except FileNotFoundError:
                pass
        del sessions[session_id]

    return {"message": "Session cleaned up"}
