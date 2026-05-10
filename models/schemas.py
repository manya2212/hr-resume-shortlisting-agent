from pydantic import BaseModel, Field
from typing import Optional

# ── JD Schema ────────────────────────────────────────────────────────────────
class JobRequirements(BaseModel):
    """
    The structured representation of a Job Description.
    LangChain's PydanticOutputParser will instruct the LLM to fill
    every field here — nothing is left to interpretation.
    """
    job_title: str = Field(description="Title of the role being hired for")
    required_skills: list[str] = Field(
        description="List of must-have technical and soft skills"
    )
    preferred_skills: list[str] = Field(
        description="Nice-to-have skills, not mandatory"
    )
    min_experience_years: int = Field(
        description="Minimum years of relevant work experience required"
    )
    required_education: str = Field(
        description="Minimum education qualification e.g. B.Tech, MBA"
    )
    key_responsibilities: list[str] = Field(
        description="Top 5 responsibilities from the JD"
    )

# ── Resume/Candidate Profile Schema ──────────────────────────────────────────
class CandidateProfile(BaseModel):
    """
    Structured extraction from a resume. The LLM reads raw resume
    text and fills this model — acting as a smart form parser.
    """
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: list[str] = Field(description="All technical and soft skills found")
    total_experience_years: float = Field(
        description="Total years of professional work experience"
    )
    education: list[str] = Field(
        description="List of degrees/certifications e.g. ['B.Tech CSE', 'AWS Certified']"
    )
    work_history: list[str] = Field(
        description="Previous job titles and companies in order"
    )
    projects: list[str] = Field(
        description="Notable projects or portfolio items"
    )
    raw_text: Optional[str] = None  # kept internally; not sent to LLM in logs (PII risk)

# ── Per-Dimension Score ───────────────────────────────────────────────────────
class DimensionScore(BaseModel):
    """
    One row in the rubric table. The LLM must score AND justify.
    This makes the scoring transparent and auditable.
    """
    score: float = Field(ge=0, le=10, description="Score between 0 and 10")
    justification: str = Field(description="One-line reason for this score")

# ── Full Candidate Score ──────────────────────────────────────────────────────
class CandidateScore(BaseModel):
    """
    The complete rubric output for one candidate. Weighted total
    is computed programmatically from the 5 dimension scores —
    NOT by the LLM — to prevent hallucination on arithmetic.
    """
    candidate_name: str
    skills_match: DimensionScore        # weight 30%
    experience_relevance: DimensionScore  # weight 25%
    education_certs: DimensionScore     # weight 15%
    project_portfolio: DimensionScore   # weight 20%
    communication_quality: DimensionScore  # weight 10%
    weighted_total: Optional[float] = None  # computed in Python, not by LLM
    recommendation: Optional[str] = None   # "Hire" / "No Hire" / "Maybe"
    hr_override: Optional[str] = None      # populated by human-in-the-loop

    def compute_weighted_total(self) -> float:
        """
        Always compute this in Python, never trust the LLM with arithmetic.
        This is a key anti-hallucination technique.
        """
        total = (
            self.skills_match.score * 0.30 +
            self.experience_relevance.score * 0.25 +
            self.education_certs.score * 0.15 +
            self.project_portfolio.score * 0.20 +
            self.communication_quality.score * 0.10
        )
        self.weighted_total = round(total, 2)
        # Set recommendation threshold
        if total >= 7.5:
            self.recommendation = "✅ Hire"
        elif total >= 5.0:
            self.recommendation = "🟡 Maybe"
        else:
            self.recommendation = "❌ No Hire"
        return total