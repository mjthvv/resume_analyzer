"""Integration tests covering views, auth, validation, ownership isolation, and deletion."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pymupdf
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from analyzer.models import Analysis, Resume

User = get_user_model()


def create_pdf_upload(
    filename: str = "sample_resume.pdf",
    text: str | None = None,
) -> SimpleUploadedFile:
    """Generate a small in-memory PDF uploaded file with fictional resume data."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text is None:
        text = (
            "Taylor Morgan - Fictional Resume\n"
            "Skills: Python, Django, SQL, Git, HTML, CSS, scikit-learn.\n"
            "Projects: Built a portfolio web app with automated unit tests and REST API.\n"
            "Education: Bachelor of Science in Computer Science."
        )
    if text:
        page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return SimpleUploadedFile(filename, pdf_bytes, content_type="application/pdf")


class TempMediaTestCase(TestCase):
    """Isolate uploaded test PDFs in a temporary directory cleaned up after each test."""

    def setUp(self) -> None:
        super().setUp()
        self._media_dir = tempfile.mkdtemp()
        self._media_override = override_settings(MEDIA_ROOT=self._media_dir)
        self._media_override.enable()

    def tearDown(self) -> None:
        self._media_override.disable()
        shutil.rmtree(self._media_dir, ignore_errors=True)
        super().tearDown()


class PublicAndAuthFlowTests(TempMediaTestCase):
    def test_home_page_renders_successfully(self) -> None:
        response = self.client.get(reverse("analyzer:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI Resume Analyzer")
        self.assertContains(response, "not official ATS scores")

    def test_anonymous_user_redirected_from_protected_pages(self) -> None:
        protected_urls = [
            reverse("analyzer:dashboard"),
            reverse("analyzer:analyze"),
            reverse("analyzer:analysis_list"),
        ]
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])

    def test_user_can_register_login_and_logout(self) -> None:
        register_response = self.client.post(
            reverse("analyzer:register"),
            {
                "username": "alice_dev",
                "email": "alice@example.com",
                "password1": "StrongPass!2026",
                "password2": "StrongPass!2026",
            },
        )
        self.assertRedirects(register_response, reverse("analyzer:dashboard"))
        self.assertTrue(User.objects.filter(username="alice_dev").exists())

        logout_response = self.client.post(reverse("logout"))
        self.assertEqual(logout_response.status_code, 302)

        login_response = self.client.post(
            reverse("login"),
            {"username": "alice_dev", "password": "StrongPass!2026"},
        )
        self.assertRedirects(login_response, reverse("analyzer:dashboard"))


class ResumeUploadAndAnalysisTests(TempMediaTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.user_a = User.objects.create_user(
            username="user_a", email="a@example.com", password="TestPassword!123"
        )
        self.user_b = User.objects.create_user(
            username="user_b", email="b@example.com", password="TestPassword!123"
        )
        self.valid_jd = (
            "We are hiring a Junior Python Django Developer with skills in Python, "
            "Django, PostgreSQL, Docker, Git, REST API, and scikit-learn. "
            "Strong teamwork and communication are a plus."
        )

    def test_valid_upload_creates_analysis_and_renders_results(self) -> None:
        self.client.force_login(self.user_a)
        response = self.client.post(
            reverse("analyzer:analyze"),
            {
                "resume_file": create_pdf_upload("taylor_resume.pdf"),
                "job_title": "Junior Python Developer",
                "job_description": self.valid_jd,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Resume.objects.count(), 1)
        self.assertEqual(Analysis.objects.count(), 1)

        analysis = Analysis.objects.first()
        self.assertRedirects(
            response, reverse("analyzer:analysis_detail", kwargs={"pk": analysis.pk})
        )
        self.assertContains(response, "Junior Python Developer")
        self.assertContains(response, "taylor_resume.pdf")
        self.assertContains(response, "Matched Skills")
        self.assertContains(response, "Missing Skills")
        self.assertContains(response, "Docker")
        self.assertContains(response, "Python")
        self.assertTrue(Path(analysis.resume.file.path).exists())

    def test_rejects_non_pdf_extension(self) -> None:
        self.client.force_login(self.user_a)
        fake_txt = SimpleUploadedFile("resume.txt", b"hello", content_type="text/plain")
        response = self.client.post(
            reverse("analyzer:analyze"),
            {"resume_file": fake_txt, "job_description": self.valid_jd},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Only PDF files")
        self.assertEqual(Analysis.objects.count(), 0)

    def test_rejects_disguised_non_pdf_file(self) -> None:
        self.client.force_login(self.user_a)
        disguised = SimpleUploadedFile(
            "evil.pdf", b"not really a pdf file", content_type="application/pdf"
        )
        response = self.client.post(
            reverse("analyzer:analyze"),
            {"resume_file": disguised, "job_description": self.valid_jd},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "valid PDF")
        self.assertEqual(Resume.objects.count(), 0)

    def test_rejects_blank_pdf_without_usable_text(self) -> None:
        self.client.force_login(self.user_a)
        blank_pdf = create_pdf_upload("scanned.pdf", text="")
        response = self.client.post(
            reverse("analyzer:analyze"),
            {"resume_file": blank_pdf, "job_description": self.valid_jd},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No usable text")
        self.assertEqual(Resume.objects.count(), 0)

    def test_rejects_short_job_description(self) -> None:
        self.client.force_login(self.user_a)
        response = self.client.post(
            reverse("analyzer:analyze"),
            {
                "resume_file": create_pdf_upload(),
                "job_description": "Too short",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "too short")
        self.assertEqual(Analysis.objects.count(), 0)

    def test_user_b_cannot_view_or_delete_user_a_analysis(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(
            reverse("analyzer:analyze"),
            {
                "resume_file": create_pdf_upload("private_a.pdf"),
                "job_title": "Secret Role",
                "job_description": self.valid_jd,
            },
        )
        analysis = Analysis.objects.get()

        # Switch to User B
        self.client.force_login(self.user_b)

        detail_resp = self.client.get(
            reverse("analyzer:analysis_detail", kwargs={"pk": analysis.pk})
        )
        self.assertEqual(detail_resp.status_code, 404)

        delete_get_resp = self.client.get(
            reverse("analyzer:analysis_delete", kwargs={"pk": analysis.pk})
        )
        self.assertEqual(delete_get_resp.status_code, 404)

        delete_post_resp = self.client.post(
            reverse("analyzer:analysis_delete", kwargs={"pk": analysis.pk})
        )
        self.assertEqual(delete_post_resp.status_code, 404)

        list_resp = self.client.get(reverse("analyzer:analysis_list"))
        self.assertNotContains(list_resp, "Secret Role")
        self.assertTrue(Analysis.objects.filter(pk=analysis.pk).exists())

    def test_owner_can_delete_analysis_and_cleans_up_pdf_file(self) -> None:
        self.client.force_login(self.user_a)
        self.client.post(
            reverse("analyzer:analyze"),
            {
                "resume_file": create_pdf_upload("delete_me.pdf"),
                "job_title": "Temporary Analysis",
                "job_description": self.valid_jd,
            },
        )
        analysis = Analysis.objects.get()
        stored_path = Path(analysis.resume.file.path)
        self.assertTrue(stored_path.exists())

        confirm_page = self.client.get(
            reverse("analyzer:analysis_delete", kwargs={"pk": analysis.pk})
        )
        self.assertEqual(confirm_page.status_code, 200)
        self.assertContains(confirm_page, "delete_me.pdf")

        with self.captureOnCommitCallbacks(execute=True):
            delete_resp = self.client.post(
                reverse("analyzer:analysis_delete", kwargs={"pk": analysis.pk})
            )
        self.assertRedirects(delete_resp, reverse("analyzer:analysis_list"))
        self.assertFalse(Analysis.objects.filter(pk=analysis.pk).exists())
        self.assertFalse(Resume.objects.filter(pk=analysis.resume_id).exists())
        self.assertFalse(stored_path.exists())
