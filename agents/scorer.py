from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from models.schemas import JobRequirements, CandidateProfile, CandidateScore
import json

def score_candidate(
    jd: JobRequirements,
    candidate: CandidateProfile
) -> CandidateScore:
    """
    The core scoring chain.
    
    Key LangChain concept here: We're using a single LLM call with a very
    detailed structured prompt to get ALL 5 dimension scores in one shot.
    This is more efficient than 5 separate calls, and consistent because
    the LLM sees all 5 dimensions together.
    
    Anti-hallucination techniques used:
    - Pydantic output parser forces valid JSON with correct field types
    - ge=0, le=10 constraints in DimensionScore reject out-of-range scores
    - weighted_total is computed in Python (Phase 1 schema), not by the LLM
    """
    parser = PydanticOutputParser(pydantic_object=CandidateScore)

    # Convert JD and candidate profile to clean strings for the prompt.
    # We deliberately exclude email/phone from the scoring prompt —
    # the LLM doesn't need PII to evaluate skills.
    jd_summary = json.dumps({
        "job_title": jd.job_title,
        "required_skills": jd.required_skills,
        "preferred_skills": jd.preferred_skills,
        "min_experience_years": jd.min_experience_years,
        "required_education": jd.required_education,
        "key_responsibilities": jd.key_responsibilities
    }, indent=2)

    # Strip PII from the profile before sending to cloud LLM
    candidate_summary = json.dumps({
        "name": candidate.full_name,
        "skills": candidate.skills,
        "total_experience_years": candidate.total_experience_years,
        "education": candidate.education,
        "work_history": candidate.work_history,
        "projects": candidate.projects
    }, indent=2)

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            """You are a senior HR evaluator with 10+ years of experience. 
            Score this candidate against the job description using the exact 
            rubric provided. Be honest, specific, and evidence-based.
            
            SCORING RUBRIC:
            - skills_match (0-10): 
              0-3 = <30% skills match, 4-6 = 50-70% match, 7-10 = >85% match
            - experience_relevance (0-10): 
              0-3 = unrelated domain, 4-6 = adjacent domain, 7-10 = exact domain & seniority
            - education_certs (0-10): 
              0-3 = does not meet minimum, 4-6 = meets minimum, 7-10 = exceeds + extra certs
            - project_portfolio (0-10): 
              0-3 = no evidence, 4-6 = 1-2 generic projects, 7-10 = strong relevant portfolio
            - communication_quality (0-10): 
              0-3 = poor structure, 4-6 = adequate clarity, 7-10 = crisp and impactful
            
            Each justification MUST be one specific sentence citing evidence from the resume.
            Do NOT give generic justifications like "the candidate has some experience."
            
            {format_instructions}"""
        ),
        (
            "human",
            """JOB DESCRIPTION:
{jd_summary}

CANDIDATE PROFILE:
{candidate_summary}

Score this candidate across all 5 rubric dimensions."""
        )
    ])

    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    chain = prompt | llm | parser

    score: CandidateScore = chain.invoke({
        "jd_summary": jd_summary,
        "candidate_summary": candidate_summary,
        "format_instructions": parser.get_format_instructions()
    })

    score.candidate_name = candidate.full_name

    # CRITICAL: Compute weighted total in Python, not LLM
    score.compute_weighted_total()

    return score