"""Explainable TF-IDF + cosine similarity resume matching engine.

Scores are advisory text-similarity metrics between the uploaded resume and
the submitted job description. They are NOT official ATS scores or hiring
probability predictions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .skill_extractor import extract_skills, group_skills_by_category

MIN_MEANINGFUL_TOKENS = 3

# Keep common resume/JD filler low-impact beyond standard English stopwords.
_EXTRA_STOPWORDS = frozenset(
    {
        "resume",
        "cv",
        "candidate",
        "applicant",
        "position",
        "role",
        "responsibilities",
        "requirements",
        "qualifications",
        "preferred",
        "required",
        "ability",
        "experience",
        "years",
        "year",
        "strong",
        "excellent",
        "good",
        "working",
        "knowledge",
        "using",
        "work",
        "team",
        "company",
        "looking",
        "seeking",
        "including",
        "must",
        "plus",
        "etc",
    }
)


@dataclass(frozen=True)
class AnalysisResult:
    """Complete structured output from matching a resume to a job description."""

    similarity_score: float
    text_similarity_score: float
    skill_match_score: float | None
    matched_skills: list[dict[str, str]]
    missing_skills: list[dict[str, str]]
    resume_only_skills: list[dict[str, str]]
    matched_by_category: dict[str, list[str]]
    missing_by_category: dict[str, list[str]]
    recommendations: list[str]
    top_matching_terms: list[str]
    score_label: str
    score_explanation: str
    warnings: list[str]


def normalize_text(text: str) -> str:
    """Normalize text for TF-IDF comparison while preserving technical tokens."""
    if not text:
        return ""

    cleaned = text.lower()
    # Preserve common tech symbols by mapping them to stable alphanumeric tokens
    # so scikit-learn's default word tokenizer does not drop C++, C#, .NET, etc.
    replacements = (
        ("c++", "cplusplus"),
        ("c#", "csharp"),
        (".net", "dotnet"),
        ("node.js", "nodejs"),
        ("react.js", "reactjs"),
        ("vue.js", "vuejs"),
        ("next.js", "nextjs"),
        ("express.js", "expressjs"),
        ("ci/cd", "cicd"),
        ("scikit-learn", "scikitlearn"),
        ("tf-idf", "tfidf"),
    )
    for source, target in replacements:
        cleaned = cleaned.replace(source, target)

    # Remove URLs and email addresses so contact info does not skew similarity.
    cleaned = re.sub(r"https?://\S+|www\.\S+", " ", cleaned)
    cleaned = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", " ", cleaned)
    # Collapse punctuation/whitespace.
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _compute_tfidf_similarity(
    resume_norm: str, job_norm: str
) -> tuple[float, list[str], list[str]]:
    """Compute TF-IDF cosine similarity (0-100) and overlapping key terms."""
    warnings: list[str] = []

    if (
        len(resume_norm.split()) < MIN_MEANINGFUL_TOKENS
        or len(job_norm.split()) < MIN_MEANINGFUL_TOKENS
    ):
        warnings.append(
            "One of the texts is very short, so text similarity may be less reliable."
        )
        if not resume_norm or not job_norm:
            return 0.0, [], warnings

    # Use unigrams on 2-document resume/JD comparisons so differently ordered
    # sentences do not inflate the denominator with unshared adjacent word pairs;
    # multi-word skills (e.g., "Machine Learning", "REST API") are captured
    # explicitly by skill_extractor.py.
    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 1),
        sublinear_tf=True,
        min_df=1,
    )

    try:
        tfidf_matrix = vectorizer.fit_transform([resume_norm, job_norm])
    except ValueError:
        # Empty vocabulary (e.g., only stopwords or numbers).
        warnings.append(
            "Not enough meaningful keywords were found to compute TF-IDF similarity."
        )
        return 0.0, [], warnings

    similarity_raw = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
    similarity_pct = max(0.0, min(100.0, similarity_raw * 100.0))

    # Extract top shared non-filler terms to explain *why* the score occurred.
    feature_names = vectorizer.get_feature_names_out()
    vec_resume = tfidf_matrix[0].toarray().ravel()
    vec_job = tfidf_matrix[1].toarray().ravel()
    overlap_weights = vec_resume * vec_job

    shared_indices = overlap_weights.argsort()[::-1]
    top_terms: list[str] = []
    for idx in shared_indices:
        if overlap_weights[idx] <= 0:
            break
        term = str(feature_names[idx])
        if term in _EXTRA_STOPWORDS:
            continue
        if len(term) < 2:
            continue
        # Restore human-readable tokens for display.
        display_term = (
            term.replace("cplusplus", "C++")
            .replace("csharp", "C#")
            .replace("dotnet", ".NET")
            .replace("nodejs", "Node.js")
            .replace("reactjs", "React.js")
            .replace("vuejs", "Vue.js")
            .replace("nextjs", "Next.js")
            .replace("expressjs", "Express.js")
            .replace("cicd", "CI/CD")
            .replace("scikitlearn", "scikit-learn")
            .replace("tfidf", "TF-IDF")
        )
        top_terms.append(display_term)
        if len(top_terms) >= 12:
            break

    return round(similarity_pct, 1), top_terms, warnings


def _classify_score(score: float) -> tuple[str, str]:
    """Return an accessible label and plain-language explanation for the score."""
    if score >= 75:
        return (
            "Strong textual alignment",
            "Your resume shares substantial terminology and listed skills with this job description. "
            "Still review the missing skills and tailor your bullet points to highlight concrete outcomes.",
        )
    if score >= 50:
        return (
            "Moderate textual alignment",
            "Your resume overlaps meaningfully with the role, though several terms or skills from the "
            "job description are missing or worded differently.",
        )
    if score >= 25:
        return (
            "Partial textual alignment",
            "Some relevant overlap was detected, but important keywords or skills from the job description "
            "do not clearly appear in your resume.",
        )
    return (
        "Low textual alignment",
        "Relatively few matching terms or dictionary skills were detected. "
        "This may reflect a different target role, different phrasing, or a sparse resume extract.",
    )


def _build_recommendations(
    resume_text: str,
    job_description: str,
    matched_skills: list[dict[str, str]],
    missing_skills: list[dict[str, str]],
    text_similarity_score: float,
) -> list[str]:
    """Generate practical, honest recommendations grounded in the extracted data."""
    recommendations: list[str] = []

    if missing_skills:
        missing_names = [item["name"] for item in missing_skills]
        top_missing = ", ".join(missing_names[:6])
        recommendations.append(
            f"Review these job-description skills that were not detected in your resume: {top_missing}. "
            "Add only the ones you genuinely have experience with, supported by specific projects or tasks."
        )

        # Group advice by high-impact technical categories.
        missing_grouped = group_skills_by_category(missing_skills)
        for category in ("Programming Languages", "Frameworks & Libraries", "Data & AI/ML", "Databases", "Cloud & DevOps"):
            items = missing_grouped.get(category)
            if items and len(items) >= 2:
                sample = ", ".join(items[:4])
                recommendations.append(
                    f"In {category}, consider clarifying any relevant exposure to {sample} "
                    "or noting related fundamentals you have practiced."
                )
    else:
        recommendations.append(
            "Every skill detected in the job description from our dictionary also appeared in your resume. "
            "Double-check the posting manually for domain-specific tools or certifications not yet in our list."
        )

    # Check for measurable outcomes (numbers / percentages) in the resume.
    has_metrics = bool(re.search(r"\b\d+(\.\d+)?\s*(%|x|\+|users|requests|ms|hrs|hours|days|projects)\b", resume_text, re.IGNORECASE))
    if not has_metrics:
        recommendations.append(
            "Consider quantifying your impact where truthful (for example: time saved, test count, "
            "dataset size, or response latency) to make experience easier to evaluate."
        )

    # Check resume length for sparse extraction or overly brief content.
    resume_word_count = len(resume_text.split())
    if resume_word_count < 150:
        recommendations.append(
            "The extracted resume text is fairly brief (under 150 words). Make sure key projects, "
            "skills, and coursework are written as selectable text rather than embedded inside graphics."
        )

    # Check for standard section cues.
    lower_resume = resume_text.lower()
    missing_sections = [
        label
        for label, keywords in (
            ("Projects", ("project", "portfolio")),
            ("Skills", ("skill", "technolog", "stack")),
            ("Education", ("education", "university", "college", "degree", "b.tech", "b.sc", "bachelor")),
        )
        if not any(kw in lower_resume for kw in keywords)
    ]
    if missing_sections:
        recommendations.append(
            f"Clear section headings such as {', '.join(missing_sections)} help both human readers "
            "and automated text parsers locate your strengths quickly."
        )

    # Check phrasing alignment if skills matched well but raw TF-IDF similarity is lower.
    if matched_skills and text_similarity_score < 40:
        recommendations.append(
            "You already share several required skills, but the overall wording differs from the posting. "
            "Mirror clear, accurate phrasing from the job description where it naturally describes your work."
        )

    # Always include honesty reminder only once if list is very short.
    if len(job_description.split()) < 40:
        recommendations.append(
            "The job description you pasted is quite short. Including the full requirements section "
            "usually yields a more informative comparison."
        )

    return recommendations[:6]


def analyze_resume(resume_text: str, job_description: str) -> AnalysisResult:
    """Run the full explainable resume-to-job-description analysis pipeline.

    Uses scikit-learn TF-IDF + cosine similarity alongside deterministic skill
    extraction. The returned ``similarity_score`` is a pure TF-IDF cosine
    similarity percentage (0-100), rounded to one decimal place.
    """
    resume_text = (resume_text or "").strip()
    job_description = (job_description or "").strip()

    resume_norm = normalize_text(resume_text)
    job_norm = normalize_text(job_description)

    tfidf_score, top_terms, warnings = _compute_tfidf_similarity(resume_norm, job_norm)

    resume_skills = extract_skills(resume_text)
    job_skills = extract_skills(job_description)

    resume_skill_names = {item["name"] for item in resume_skills}
    job_skill_names = {item["name"] for item in job_skills}

    matched_skills = [item for item in job_skills if item["name"] in resume_skill_names]
    missing_skills = [item for item in job_skills if item["name"] not in resume_skill_names]
    resume_only_skills = [item for item in resume_skills if item["name"] not in job_skill_names]

    skill_match_score: float | None = None
    if job_skills:
        skill_match_score = round((len(matched_skills) / len(job_skills)) * 100.0, 1)
    else:
        warnings.append(
            "No skills from the curated dictionary were detected in the job description; "
            "only general TF-IDF text similarity is shown."
        )

    # Keep overall similarity score strictly grounded in TF-IDF cosine similarity
    # (0-100) so its meaning matches the explanation transparently.
    overall_score = round(tfidf_score, 1)

    score_label, score_explanation = _classify_score(overall_score)
    recommendations = _build_recommendations(
        resume_text=resume_text,
        job_description=job_description,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        text_similarity_score=tfidf_score,
    )

    return AnalysisResult(
        similarity_score=overall_score,
        text_similarity_score=tfidf_score,
        skill_match_score=skill_match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        resume_only_skills=resume_only_skills,
        matched_by_category=group_skills_by_category(matched_skills),
        missing_by_category=group_skills_by_category(missing_skills),
        recommendations=recommendations,
        top_matching_terms=top_terms,
        score_label=score_label,
        score_explanation=score_explanation,
        warnings=warnings,
    )
