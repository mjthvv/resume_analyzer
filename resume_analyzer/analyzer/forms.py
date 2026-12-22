from __future__ import annotations

from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .services.pdf_extractor import PDFExtractionError, extract_text_from_pdf

User = get_user_model()

MAX_JOB_DESCRIPTION_CHARS = 20000
MIN_JOB_DESCRIPTION_CHARS = 20
ALLOWED_PDF_CONTENT_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",  # some browsers send this for PDFs; magic bytes are verified too
}


class RegisterForm(UserCreationForm):
    """User registration form with required email and Bootstrap styling."""

    email = forms.EmailField(
        required=True,
        help_text="Used for account identification only. We never share your data.",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            css_class = "form-control"
            field.widget.attrs.setdefault("class", css_class)
            if field_name == "username":
                field.widget.attrs.setdefault("autocomplete", "username")
                field.widget.attrs.setdefault("placeholder", "Choose a username")
            elif field_name == "email":
                field.widget.attrs.setdefault("autocomplete", "email")
                field.widget.attrs.setdefault("placeholder", "you@example.com")
            elif "password" in field_name:
                field.widget.attrs.setdefault("autocomplete", "new-password")
                field.widget.attrs.setdefault("placeholder", "Enter password")

    def clean_email(self) -> str:
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email address already exists.")
        return email


class StyledAuthenticationForm(AuthenticationForm):
    """Django login form styled for Bootstrap 5."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Enter your username",
                "autocomplete": "username",
            }
        )
        self.fields["password"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        )


class ResumeAnalysisForm(forms.Form):
    """Validates a PDF resume upload and target job description input."""

    resume_file = forms.FileField(
        label="Resume (PDF)",
        help_text="Upload a text-based PDF resume (maximum 5 MB).",
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".pdf,application/pdf",
                "data-resume-file-input": "true",
            }
        ),
    )
    job_title = forms.CharField(
        label="Target role / job title (optional)",
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "e.g., Junior Python / Django Developer",
            }
        ),
    )
    job_description = forms.CharField(
        label="Job description",
        max_length=MAX_JOB_DESCRIPTION_CHARS,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 9,
                "maxlength": str(MAX_JOB_DESCRIPTION_CHARS),
                "placeholder": (
                    "Paste the full job description here, including required skills, "
                    "responsibilities, and qualifications..."
                ),
                "data-jd-input": "true",
            }
        ),
        help_text=(
            f"Include at least {MIN_JOB_DESCRIPTION_CHARS} characters "
            f"(maximum {MAX_JOB_DESCRIPTION_CHARS:,})."
        ),
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        max_mb = getattr(settings, "MAX_RESUME_UPLOAD_MB", 5)
        self.max_upload_bytes = max_mb * 1024 * 1024
        self.fields["resume_file"].help_text = (
            f"Upload a text-based PDF resume (maximum {max_mb} MB)."
        )
        self.fields["resume_file"].widget.attrs["data-max-mb"] = str(max_mb)
        self.extraction_result = None

    def clean_resume_file(self):
        uploaded_file = self.cleaned_data.get("resume_file")
        if not uploaded_file:
            raise ValidationError("Please select a PDF resume to upload.")

        original_name = Path(uploaded_file.name or "").name
        if not original_name.lower().endswith(".pdf"):
            raise ValidationError("Only PDF files (.pdf) are supported.")

        if uploaded_file.size == 0:
            raise ValidationError("The uploaded file is empty.")

        if uploaded_file.size > self.max_upload_bytes:
            max_mb = getattr(settings, "MAX_RESUME_UPLOAD_MB", 5)
            raise ValidationError(
                f"File is too large. Please upload a PDF smaller than {max_mb} MB."
            )

        content_type = getattr(uploaded_file, "content_type", "") or ""
        if content_type and content_type.lower() not in ALLOWED_PDF_CONTENT_TYPES:
            raise ValidationError(
                "Unsupported file type. Please upload a valid PDF document."
            )

        # Perform actual PDF signature and text extraction checks without trusting
        # extension or MIME type alone.
        try:
            self.extraction_result = extract_text_from_pdf(
                uploaded_file,
                max_size_bytes=self.max_upload_bytes,
            )
        except PDFExtractionError as exc:
            raise ValidationError(str(exc)) from exc

        return uploaded_file

    def clean_job_title(self) -> str:
        return (self.cleaned_data.get("job_title") or "").strip()

    def clean_job_description(self) -> str:
        jd = (self.cleaned_data.get("job_description") or "").strip()
        if not jd:
            raise ValidationError("Please paste a job description to compare against.")
        if len(jd) < MIN_JOB_DESCRIPTION_CHARS:
            raise ValidationError(
                f"The job description is too short. Please enter at least "
                f"{MIN_JOB_DESCRIPTION_CHARS} characters."
            )
        return jd
