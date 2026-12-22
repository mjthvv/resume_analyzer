"""Curated skill taxonomy and rule-based skill extraction.

Uses explicit word/token boundary checks so tricky technical skills such as
``C``, ``C++``, ``C#``, ``.NET``, ``Node.js``, and ``CI/CD`` match accurately
without false positives inside unrelated words (for example, matching ``Go``
inside ``good`` or ``Java`` inside ``JavaScript``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SkillEntry:
    """A canonical skill with its category and accepted text aliases."""

    name: str
    category: str
    aliases: tuple[str, ...] = ()


CATEGORY_ORDER: tuple[str, ...] = (
    "Programming Languages",
    "Frameworks & Libraries",
    "Data & AI/ML",
    "Databases",
    "Cloud & DevOps",
    "Tools & Practices",
    "Soft Skills",
)

SKILL_TAXONOMY: tuple[SkillEntry, ...] = (
    # Programming Languages
    SkillEntry("Python", "Programming Languages", ("python3", "python 3")),
    SkillEntry("JavaScript", "Programming Languages", ("js", "ecmascript", "es6")),
    SkillEntry("TypeScript", "Programming Languages", ("ts",)),
    SkillEntry("Java", "Programming Languages", ()),
    SkillEntry("C++", "Programming Languages", ("cpp",)),
    SkillEntry("C#", "Programming Languages", ("csharp", "c sharp")),
    SkillEntry("C", "Programming Languages", ()),
    SkillEntry("Go", "Programming Languages", ("golang",)),
    SkillEntry("Rust", "Programming Languages", ()),
    SkillEntry("PHP", "Programming Languages", ()),
    SkillEntry("Ruby", "Programming Languages", ()),
    SkillEntry("Kotlin", "Programming Languages", ()),
    SkillEntry("Swift", "Programming Languages", ()),
    SkillEntry("R", "Programming Languages", ()),
    SkillEntry("SQL", "Programming Languages", ()),
    SkillEntry("HTML", "Programming Languages", ("html5",)),
    SkillEntry("CSS", "Programming Languages", ("css3",)),
    SkillEntry("Bash", "Programming Languages", ("shell scripting", "shell script")),
    SkillEntry("PowerShell", "Programming Languages", ()),
    # Frameworks & Libraries
    SkillEntry("Django", "Frameworks & Libraries", ("django rest framework", "drf")),
    SkillEntry("Flask", "Frameworks & Libraries", ()),
    SkillEntry("FastAPI", "Frameworks & Libraries", ("fast api",)),
    SkillEntry("React", "Frameworks & Libraries", ("react.js", "reactjs")),
    SkillEntry("Next.js", "Frameworks & Libraries", ("nextjs",)),
    SkillEntry("Vue.js", "Frameworks & Libraries", ("vuejs", "vue")),
    SkillEntry("Angular", "Frameworks & Libraries", ("angularjs",)),
    SkillEntry("Node.js", "Frameworks & Libraries", ("nodejs",)),
    SkillEntry("Express.js", "Frameworks & Libraries", ("expressjs", "express")),
    SkillEntry("Bootstrap", "Frameworks & Libraries", ("bootstrap 5", "bootstrap5")),
    SkillEntry("Tailwind CSS", "Frameworks & Libraries", ("tailwindcss", "tailwind")),
    SkillEntry(".NET", "Frameworks & Libraries", ("dotnet", "asp.net", "asp.net core")),
    SkillEntry("Spring Boot", "Frameworks & Libraries", ("springboot",)),
    SkillEntry("GraphQL", "Frameworks & Libraries", ()),
    SkillEntry("REST API", "Frameworks & Libraries", ("rest apis", "restful api", "restful apis", "restful")),
    SkillEntry("jQuery", "Frameworks & Libraries", ()),
    SkillEntry("Celery", "Frameworks & Libraries", ()),
    # Data & AI/ML
    SkillEntry("Machine Learning", "Data & AI/ML", ("ml",)),
    SkillEntry("Deep Learning", "Data & AI/ML", ()),
    SkillEntry("Natural Language Processing", "Data & AI/ML", ("nlp",)),
    SkillEntry("Computer Vision", "Data & AI/ML", ()),
    SkillEntry("scikit-learn", "Data & AI/ML", ("sklearn", "scikit learn")),
    SkillEntry("PyTorch", "Data & AI/ML", ("pytorch",)),
    SkillEntry("TensorFlow", "Data & AI/ML", ("tensorflow",)),
    SkillEntry("Keras", "Data & AI/ML", ()),
    SkillEntry("Pandas", "Data & AI/ML", ()),
    SkillEntry("NumPy", "Data & AI/ML", ("numpy",)),
    SkillEntry("SciPy", "Data & AI/ML", ("scipy",)),
    SkillEntry("NLTK", "Data & AI/ML", ()),
    SkillEntry("spaCy", "Data & AI/ML", ("spacy",)),
    SkillEntry("Matplotlib", "Data & AI/ML", ()),
    SkillEntry("Seaborn", "Data & AI/ML", ()),
    SkillEntry("Data Analysis", "Data & AI/ML", ("data analytics",)),
    SkillEntry("Data Visualization", "Data & AI/ML", ()),
    SkillEntry("Feature Engineering", "Data & AI/ML", ()),
    SkillEntry("TF-IDF", "Data & AI/ML", ("tfidf", "tf idf")),
    SkillEntry("Statistics", "Data & AI/ML", ("statistical analysis",)),
    SkillEntry("Power BI", "Data & AI/ML", ("powerbi",)),
    SkillEntry("Tableau", "Data & AI/ML", ()),
    SkillEntry("Jupyter", "Data & AI/ML", ("jupyter notebook", "jupyter notebooks")),
    SkillEntry("Apache Spark", "Data & AI/ML", ("pyspark",)),
    # Databases
    SkillEntry("PostgreSQL", "Databases", ("postgres",)),
    SkillEntry("MySQL", "Databases", ()),
    SkillEntry("SQLite", "Databases", ("sqlite3",)),
    SkillEntry("MongoDB", "Databases", ("mongo",)),
    SkillEntry("Redis", "Databases", ()),
    SkillEntry("Elasticsearch", "Databases", ("elastic search",)),
    SkillEntry("Oracle", "Databases", ("oracle db",)),
    SkillEntry("SQL Server", "Databases", ("mssql", "ms sql")),
    SkillEntry("Firebase", "Databases", ()),
    SkillEntry("Supabase", "Databases", ()),
    # Cloud & DevOps
    SkillEntry("AWS", "Cloud & DevOps", ("amazon web services",)),
    SkillEntry("Azure", "Cloud & DevOps", ("microsoft azure",)),
    SkillEntry("Google Cloud", "Cloud & DevOps", ("gcp", "google cloud platform")),
    SkillEntry("Docker", "Cloud & DevOps", ("containerization",)),
    SkillEntry("Kubernetes", "Cloud & DevOps", ("k8s",)),
    SkillEntry("CI/CD", "Cloud & DevOps", ("ci cd", "continuous integration", "continuous deployment")),
    SkillEntry("GitHub Actions", "Cloud & DevOps", ()),
    SkillEntry("Jenkins", "Cloud & DevOps", ()),
    SkillEntry("Terraform", "Cloud & DevOps", ()),
    SkillEntry("Linux", "Cloud & DevOps", ("ubuntu", "debian")),
    SkillEntry("Nginx", "Cloud & DevOps", ()),
    SkillEntry("Gunicorn", "Cloud & DevOps", ()),
    SkillEntry("Heroku", "Cloud & DevOps", ()),
    # Tools & Practices
    SkillEntry("Git", "Tools & Practices", ()),
    SkillEntry("GitHub", "Tools & Practices", ()),
    SkillEntry("GitLab", "Tools & Practices", ()),
    SkillEntry("Unit Testing", "Tools & Practices", ("unit tests", "pytest", "unittest")),
    SkillEntry("Automated Testing", "Tools & Practices", ("selenium", "playwright", "test automation")),
    SkillEntry("Agile", "Tools & Practices", ("scrum", "kanban")),
    SkillEntry("Jira", "Tools & Practices", ()),
    SkillEntry("Postman", "Tools & Practices", ()),
    SkillEntry("VS Code", "Tools & Practices", ("vscode", "visual studio code")),
    SkillEntry("Figma", "Tools & Practices", ()),
    SkillEntry("Excel", "Tools & Practices", ("microsoft excel", "ms excel")),
    SkillEntry("Microservices", "Tools & Practices", ()),
    SkillEntry("Web Scraping", "Tools & Practices", ("beautifulsoup", "scrapy")),
    SkillEntry("OAuth", "Tools & Practices", ("jwt", "json web token")),
    SkillEntry("Security", "Tools & Practices", ("owasp", "cybersecurity", "web security")),
    # Soft Skills
    SkillEntry("Communication", "Soft Skills", ("written communication", "verbal communication")),
    SkillEntry("Teamwork", "Soft Skills", ("collaboration", "collaborative", "cross-functional")),
    SkillEntry("Problem Solving", "Soft Skills", ("problem-solving", "analytical thinking")),
    SkillEntry("Leadership", "Soft Skills", ("mentoring", "mentorship", "team leadership")),
    SkillEntry("Time Management", "Soft Skills", ("prioritization",)),
    SkillEntry("Project Management", "Soft Skills", ()),
    SkillEntry("Adaptability", "Soft Skills", ("fast learner", "quick learner")),
    SkillEntry("Attention to Detail", "Soft Skills", ("detail-oriented",)),
    SkillEntry("Documentation", "Soft Skills", ("technical writing", "technical documentation")),
    SkillEntry("Presentation", "Soft Skills", ("presentations", "public speaking")),
)

# Skills whose short names are ambiguous unless matched case-sensitively
# or in clear technical context.
_CASE_SENSITIVE_TERMS = {"R", "C", "Go", "JS", "TS", "ML"}


def _compile_term_pattern(term: str) -> re.Pattern[str]:
    """Compile a boundary-safe regex pattern for a skill name or alias."""
    escaped = re.escape(term)
    flags = 0 if term in _CASE_SENSITIVE_TERMS else re.IGNORECASE

    # Word characters exclude symbols like +, #, ., /; use explicit lookarounds
    # so tokens like C++, C#, .NET, and CI/CD do not falsely match substrings.
    prefix = r"(?<![A-Za-z0-9_+#])"
    suffix = r"(?![A-Za-z0-9_+#])"

    if term == "C":
        # Avoid matching "C++" or "C#" or middle initials like "John C. Doe".
        suffix = r"(?![A-Za-z0-9_+#\.])"
    elif term == "Java":
        suffix = r"(?![A-Za-z0-9_+#]|script)"
    elif term == "Git":
        suffix = r"(?![A-Za-z0-9_+#]|hub|lab)"
    elif term == "SQL":
        # Still allow "SQL" when separate, without colliding with "MySQL"/"PostgreSQL".
        prefix = r"(?<![A-Za-z0-9_+#])"
    elif term == "R":
        # Match standalone uppercase R surrounded by punctuation/whitespace,
        # avoiding initials like "R. Smith".
        prefix = r"(?<![A-Za-z0-9_\.])"
        suffix = r"(?![A-Za-z0-9_\.])"
    elif term == "Go":
        # Avoid matching capitalized "Go" at the start of ordinary sentences
        # like "Go to market" unless used in common technical contexts.
        prefix = r"(?<![A-Za-z0-9_])"
        suffix = r"(?![A-Za-z0-9_])"

    return re.compile(f"{prefix}{escaped}{suffix}", flags)


# Precompile once at import time for fast repeated analyses.
_COMPILED_SKILL_PATTERNS: tuple[tuple[SkillEntry, tuple[re.Pattern[str], ...]], ...] = tuple(
    (
        entry,
        tuple(
            _compile_term_pattern(term)
            for term in (entry.name, *entry.aliases)
        ),
    )
    for entry in SKILL_TAXONOMY
)

_SKILL_CATEGORY_MAP: dict[str, str] = {entry.name: entry.category for entry in SKILL_TAXONOMY}


def get_skill_category(skill_name: str) -> str:
    """Return the category label for a canonical skill name."""
    return _SKILL_CATEGORY_MAP.get(skill_name, "Other")


def _matches_special_context(entry: SkillEntry, pattern: re.Pattern[str], text: str) -> bool:
    """Apply extra precision guards for ultra-short ambiguous language names."""
    if entry.name == "Go":
        for match in pattern.finditer(text):
            matched = match.group(0)
            if matched.lower() == "golang":
                return True
            # Check trailing words to ignore phrases like "Go to", "Go through".
            after = text[match.end() : match.end() + 14].lower()
            if re.match(r"^\s+(to|through|beyond|ahead|live|into|on|with\s+us)\b", after):
                continue
            return True
        return False

    if entry.name == "R":
        for match in pattern.finditer(text):
            if match.group(0) != "R":
                continue
            # Avoid sentence fragments like "R & D" or "R&D".
            after = text[match.end() : match.end() + 6]
            if re.match(r"^\s*&\s*D\b", after):
                continue
            return True
        return False

    return pattern.search(text) is not None


def extract_skills(text: str) -> list[dict[str, str]]:
    """Extract canonical skills present in ``text``.

    Returns:
        List of ``{"name": ..., "category": ...}`` dicts sorted by category
        order and skill name.
    """
    if not text or not text.strip():
        return []

    found: dict[str, str] = {}
    for entry, patterns in _COMPILED_SKILL_PATTERNS:
        for pattern in patterns:
            if _matches_special_context(entry, pattern, text):
                found[entry.name] = entry.category
                break

    category_rank = {category: idx for idx, category in enumerate(CATEGORY_ORDER)}
    return [
        {"name": name, "category": category}
        for name, category in sorted(
            found.items(),
            key=lambda item: (category_rank.get(item[1], len(CATEGORY_ORDER)), item[0].lower()),
        )
    ]


def group_skills_by_category(skills: list[dict[str, str]]) -> dict[str, list[str]]:
    """Group a list of skill dicts into an ordered mapping of category -> names."""
    grouped: dict[str, list[str]] = {}
    category_rank = {category: idx for idx, category in enumerate(CATEGORY_ORDER)}

    for skill in sorted(
        skills,
        key=lambda item: (
            category_rank.get(item.get("category", "Other"), len(CATEGORY_ORDER)),
            item.get("name", "").lower(),
        ),
    ):
        category = skill.get("category", "Other")
        name = skill.get("name", "")
        if not name:
            continue
        grouped.setdefault(category, []).append(name)

    return grouped
