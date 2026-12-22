# AI Resume Analyzer

A full-stack **Django + NLP/ML** web application that lets users upload a PDF resume, paste a target job description, and receive an explainable comparison of text similarity, matched skills, missing skills, and practical improvement suggestions.

> **Important disclaimer:** Similarity percentages are advisory text-overlap metrics computed with **TF-IDF and cosine similarity**. They are **not** official ATS scores, hiring probabilities, or guarantees of job outcomes. Automated text extraction and dictionary matching can miss synonyms, formatting, or scanned image text.

## Features

- **Public Landing Page:** Clear overview of the tool, workflow, and privacy approach.
- **Authentication & Isolation:** User registration, login, and POST logout using Django's built-in authentication. Every resume and analysis is strictly scoped to its owner.
- **Safe PDF Upload & Validation:**
  - Enforces `.pdf` extension, 5 MB default upload limit, allowed content types, and `%PDF-` signature checks.
  - Handles empty, corrupted, password-protected, and scanned/image-only PDFs gracefully.
  - Stores uploads locally under UUID filenames in `media/` (never trusting user filenames as disk paths).
- **Explainable Analysis Pipeline (Local — No Paid APIs Required):**
  - PDF text extraction via **PyMuPDF (`pymupdf`)**.
  - Boundary-safe skill extraction against a curated, categorized skill taxonomy (`Programming Languages`, `Frameworks & Libraries`, `Data & AI/ML`, `Databases`, `Cloud & DevOps`, `Tools & Practices`, `Soft Skills`) that properly handles tokens like `C++`, `C#`, `.NET`, `Node.js`, and `CI/CD`.
  - Text normalization + **scikit-learn `TfidfVectorizer` (unigrams, sublinear TF)** and **cosine similarity** (0–100%).
  - Top overlapping keywords that explain why the similarity score occurred.
  - Actionable, honest recommendations grounded in missing skills and resume cues (metrics, length, standard section headings).
- **Results, Dashboard & History:**
  - Accessible visual score ring and skill badges (using icons and text, never color alone).
  - Dashboard with total analyses, uploaded resumes, average score, highest score, and recent comparisons.
  - Searchable, sortable, paginated analysis history.
  - Delete confirmation view that clearly explains what is removed and cleans up orphaned PDF files from disk.
- **Django Admin:** Configured with helpful list displays, filters, and search while excluding full extracted resume text from admin forms.

## Technology Stack

- **Backend:** Python (3.11+ recommended; verified on Python 3.15.3), Django
- **Database:** SQLite (local development)
- **Frontend:** HTML5, CSS3, Bootstrap 5 (CDN), vanilla JavaScript
- **PDF & ML/NLP:** PyMuPDF (`pymupdf`), scikit-learn (`TfidfVectorizer`, `cosine_similarity`)
- **Auth:** Django built-in authentication

## Project Structure

```text
resume_analyzer/
├── manage.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
├── resume_analyzer/          # Django project config (settings, urls, wsgi, asgi)
├── analyzer/
│   ├── services/
│   │   ├── pdf_extractor.py  # Safe PDF validation & PyMuPDF text extraction
│   │   ├── skill_extractor.py# Curated categorized skill taxonomy & matching
│   │   └── resume_matcher.py # Normalization, TF-IDF cosine similarity, recommendations
│   ├── templates/analyzer/   # Base layout, home, dashboard, analyze, detail, history, delete
│   ├── static/analyzer/      # Custom CSS & small vanilla JS enhancements
│   ├── tests/                # Service unit tests & end-to-end view/security tests
│   ├── models.py             # Resume & Analysis models + safe file cleanup signal
│   ├── forms.py              # Auth forms & server-side PDF/JD validation form
│   ├── views.py              # Thin views with @login_required and ownership filtering
│   ├── urls.py
│   └── admin.py
├── templates/registration/   # Login, register, and logged-out templates
└── media/                    # Local PDF uploads (git-ignored)
```

## Setup Instructions

### Windows (PowerShell)

```powershell
# Navigate into the Django project directory (containing manage.py)
cd resume_analyzer

# Create and activate a virtual environment (if you don't already have one)
python -m venv venv
.\venv\Scripts\Activate.ps1

# If PowerShell blocks activation for this session:
# Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# Apply database migrations
python manage.py migrate

# Optional: create an admin account
python manage.py createsuperuser

# Run the development server
python manage.py runserver
```

### macOS / Linux

```bash
cd resume_analyzer
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # optional
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

## Environment Variables

Copy `.env.example` to `.env` (or export variables in your shell) when configuring environments beyond local development:

- `DJANGO_SECRET_KEY` — set a long, random secret key in production.
- `DJANGO_DEBUG` — `True` for local dev, `False` in production (enables secure cookie flags).
- `DJANGO_ALLOWED_HOSTS` — comma-separated list of allowed hosts.
- `MAX_RESUME_UPLOAD_MB` — upload size limit in MB (default: `5`).

## Running Checks and Tests

```powershell
python manage.py check
python manage.py test
```

The test suite generates small fictional PDFs in memory via PyMuPDF and stores uploads inside a temporary media directory that is cleaned up after each test.

## How the Matching Works (and Its Limitations)

1. **PDF Extraction:** PyMuPDF reads selectable text from up to 25 pages. Scanned/image-only PDFs are rejected clearly instead of returning empty scores.
2. **Normalization:** Contact details (emails, URLs) are removed so they do not skew similarity, and technical tokens like `C++`, `C#`, `.NET`, `Node.js`, and `CI/CD` are mapped to stable alphanumeric tokens before tokenization.
3. **TF-IDF + Cosine Similarity:** `TfidfVectorizer(stop_words="english", ngram_range=(1, 1), sublinear_tf=True)` embeds the resume and job description into the same vector space, then `cosine_similarity` measures the angle between them (scaled to 0–100%).
4. **Skill Dictionary Comparison:** A deterministic taxonomy checks both texts using token-boundary regexes and groups results into matched, missing, and additional skills.

**Limitations:**
- TF-IDF captures lexical overlap, not semantic meaning (e.g., it may treat synonyms like "ML" and "predictive modeling" differently outside explicit skill aliases).
- A short or generic job description reduces score reliability.
- Scanned image PDFs require OCR, which is not included in the local MVP.
- The curated skill dictionary can be expanded over time as new tools emerge.

## Future Improvements

- Optional OCR fallback (e.g., Tesseract) for scanned image PDFs.
- Editable/reusable saved resume library and saved job-description templates.
- Downloadable PDF or CSV export of an analysis report.
- Semantic similarity comparison option using local sentence embeddings.
- Password reset email configuration and production deployment guide (PostgreSQL + Gunicorn + Nginx).
