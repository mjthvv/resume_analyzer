"""Unit tests for PDF extraction, skill extraction, and TF-IDF matching services."""

from __future__ import annotations

import io

import pymupdf
from django.test import SimpleTestCase

from analyzer.services.pdf_extractor import PDFExtractionError, extract_text_from_pdf
from analyzer.services.resume_matcher import analyze_resume, normalize_text
from analyzer.services.skill_extractor import extract_skills, group_skills_by_category


def make_pdf_bytes(text: str | None = None, *, pages: int = 1) -> bytes:
    """Create a small in-memory PDF with optional fictional text."""
    doc = pymupdf.open()
    for page_idx in range(pages):
        page = doc.new_page()
        if text:
            content = text if page_idx == 0 else f"{text}\nPage {page_idx + 1}"
            page.insert_text((72, 72), content)
    data = doc.tobytes()
    doc.close()
    return data


def make_encrypted_pdf_bytes(text: str, user_password: str = "secret123") -> bytes:
    """Create a password-protected PDF in memory."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner123",
        user_pw=user_password,
    )
    doc.close()
    return data


class PDFExtractorTests(SimpleTestCase):
    def test_extracts_text_from_valid_pdf(self) -> None:
        sample_text = (
            "Alex Jordan - Fictional Resume\n"
            "Skills: Python, Django, SQL, Git, Docker, scikit-learn.\n"
            "Built REST APIs and automated tests for web applications."
        )
        pdf_stream = io.BytesIO(make_pdf_bytes(sample_text))
        result = extract_text_from_pdf(pdf_stream)

        self.assertIn("Python", result.text)
        self.assertIn("Django", result.text)
        self.assertEqual(result.page_count, 1)
        self.assertGreater(result.char_count, 50)
        self.assertEqual(result.warnings, [])

    def test_rejects_empty_file(self) -> None:
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(io.BytesIO(b""))
        self.assertIn("empty", str(ctx.exception).lower())

    def test_rejects_non_pdf_bytes(self) -> None:
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(io.BytesIO(b"<html>not a pdf</html>"))
        self.assertIn("valid pdf", str(ctx.exception).lower())

    def test_rejects_corrupted_pdf(self) -> None:
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(io.BytesIO(b"%PDF-1.4\ncorrupted-garbage-bytes"))
        self.assertIn("corrupted", str(ctx.exception).lower())

    def test_rejects_blank_or_image_only_pdf(self) -> None:
        blank_pdf = io.BytesIO(make_pdf_bytes(text=None))
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(blank_pdf)
        self.assertIn("no usable text", str(ctx.exception).lower())

    def test_rejects_oversized_pdf(self) -> None:
        pdf_bytes = make_pdf_bytes("Some valid fictional resume content with Python and Django.")
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(io.BytesIO(pdf_bytes), max_size_bytes=20)
        self.assertIn("exceeds", str(ctx.exception).lower())

    def test_rejects_password_protected_pdf(self) -> None:
        encrypted = make_encrypted_pdf_bytes("Confidential fictional resume text for testing.")
        with self.assertRaises(PDFExtractionError) as ctx:
            extract_text_from_pdf(io.BytesIO(encrypted))
        self.assertIn("password-protected", str(ctx.exception).lower())


class SkillExtractorTests(SimpleTestCase):
    def test_extracts_standard_and_symbolic_skills(self) -> None:
        text = (
            "Experience with Python, C++, C#, .NET, Node.js, CI/CD, PostgreSQL, "
            "scikit-learn, Django REST Framework, Git, GitHub, and strong communication."
        )
        names = {item["name"] for item in extract_skills(text)}

        expected = {
            "Python",
            "C++",
            "C#",
            ".NET",
            "Node.js",
            "CI/CD",
            "PostgreSQL",
            "scikit-learn",
            "Django",
            "Git",
            "GitHub",
            "Communication",
        }
        self.assertTrue(expected.issubset(names), f"Missing: {expected - names}")

    def test_avoids_common_false_positives(self) -> None:
        text = (
            "I am a good team player who loves to go to conferences. "
            "JavaScript and TypeScript developer using GitHub and PostgreSQL."
        )
        names = {item["name"] for item in extract_skills(text)}

        self.assertIn("JavaScript", names)
        self.assertNotIn("Java", names)
        self.assertNotIn("Go", names)
        self.assertNotIn("Git", names)
        self.assertNotIn("C", names)
        self.assertNotIn("R", names)

    def test_empty_input_returns_empty_list(self) -> None:
        self.assertEqual(extract_skills(""), [])
        self.assertEqual(extract_skills("   "), [])

    def test_group_skills_by_category_preserves_order(self) -> None:
        skills = [
            {"name": "Teamwork", "category": "Soft Skills"},
            {"name": "Python", "category": "Programming Languages"},
            {"name": "SQL", "category": "Programming Languages"},
        ]
        grouped = group_skills_by_category(skills)
        self.assertEqual(list(grouped.keys()), ["Programming Languages", "Soft Skills"])
        self.assertEqual(grouped["Programming Languages"], ["Python", "SQL"])


class ResumeMatcherTests(SimpleTestCase):
    def test_matching_returns_bounded_score_and_expected_skills(self) -> None:
        resume = (
            "Fictional Python Developer Resume\n"
            "Summary: Built web applications with Python, Django, SQLite, HTML, CSS, and Git.\n"
            "Projects: Resume parser using scikit-learn TF-IDF and unit tests (improved speed by 30%).\n"
            "Education: B.Tech in Computer Science."
        )
        jd = (
            "Looking for a Junior Python Developer with strong Django, SQL, PostgreSQL, "
            "Docker, CI/CD, Git, REST API, and scikit-learn experience. "
            "Good communication and teamwork required."
        )

        result = analyze_resume(resume, jd)

        self.assertGreaterEqual(result.similarity_score, 0.0)
        self.assertLessEqual(result.similarity_score, 100.0)
        self.assertGreater(result.similarity_score, 10.0)
        self.assertIsNotNone(result.skill_match_score)

        matched_names = {s["name"] for s in result.matched_skills}
        missing_names = {s["name"] for s in result.missing_skills}

        self.assertIn("Python", matched_names)
        self.assertIn("Django", matched_names)
        self.assertIn("Git", matched_names)
        self.assertIn("scikit-learn", matched_names)
        self.assertIn("Docker", missing_names)
        self.assertIn("PostgreSQL", missing_names)
        self.assertTrue(result.recommendations)

    def test_identical_texts_score_very_high(self) -> None:
        text = "Python Django REST API PostgreSQL Docker unit testing machine learning scikit-learn."
        result = analyze_resume(text, text)
        self.assertGreaterEqual(result.similarity_score, 99.0)
        self.assertEqual(result.missing_skills, [])

    def test_unrelated_texts_score_low(self) -> None:
        resume = "Experienced pastry chef baking sourdough bread cakes croissants pastries ovens flour."
        jd = "Seeking backend engineer skilled in Python Django Kubernetes Terraform PostgreSQL AWS."
        result = analyze_resume(resume, jd)
        self.assertLess(result.similarity_score, 10.0)
        self.assertEqual(result.matched_skills, [])

    def test_handles_empty_and_stopword_only_inputs_gracefully(self) -> None:
        result_empty = analyze_resume("", "")
        self.assertEqual(result_empty.similarity_score, 0.0)
        self.assertTrue(result_empty.warnings)

        result_stopwords = analyze_resume("the and or but if then", "with from this that those")
        self.assertEqual(result_stopwords.similarity_score, 0.0)
        self.assertTrue(result_stopwords.warnings)

    def test_normalize_text_preserves_tech_tokens_and_strips_emails(self) -> None:
        norm = normalize_text("Contact me@example.com — skilled in C++, C#, .NET, and Node.js!")
        self.assertNotIn("example", norm)
        self.assertIn("cplusplus", norm)
        self.assertIn("csharp", norm)
        self.assertIn("dotnet", norm)
        self.assertIn("nodejs", norm)
