from __future__ import annotations

import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver


def sanitize_original_filename(filename: str) -> str:
    """Return a clean display basename stripped of directory components."""
    base_name = Path(filename or "resume.pdf").name
    # Strip control characters and keep a sensible length.
    cleaned = "".join(ch for ch in base_name if ch.isprintable()).strip()
    return (cleaned or "resume.pdf")[:255]


def resume_upload_path(instance: "Resume", filename: str) -> str:
    """Store uploaded PDFs under a non-guessable UUID filename per user."""
    user_folder = str(instance.user_id) if instance.user_id else "anonymous"
    return os.path.join("resumes", user_folder, f"{uuid.uuid4().hex}.pdf")


class Resume(models.Model):
    """Uploaded PDF resume owned by a specific user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resumes",
    )
    file = models.FileField(upload_to=resume_upload_path)
    original_filename = models.CharField(max_length=255)
    extracted_text = models.TextField(blank=True)
    page_count = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [
            models.Index(fields=["user", "-uploaded_at"], name="idx_resume_user_uploaded"),
        ]

    def __str__(self) -> str:
        return f"{self.original_filename} ({self.user.username})"

    def save(self, *args, **kwargs) -> None:
        self.original_filename = sanitize_original_filename(self.original_filename)
        super().save(*args, **kwargs)


class Analysis(models.Model):
    """Saved comparison between a user's Resume and a target job description.

    Ownership is derived consistently through ``resume.user`` to avoid
    redundant foreign keys and keep access checks unambiguous.
    """

    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="analyses",
    )
    job_title = models.CharField(max_length=150, blank=True)
    job_description = models.TextField()
    similarity_score = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="TF-IDF cosine similarity percentage (0-100). Advisory only.",
    )
    skill_match_score = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(100.0)],
        help_text="Percentage of detected job-description dictionary skills found in the resume.",
    )
    matched_skills = models.JSONField(default=list, blank=True)
    missing_skills = models.JSONField(default=list, blank=True)
    resume_only_skills = models.JSONField(default=list, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    top_matching_terms = models.JSONField(default=list, blank=True)
    score_label = models.CharField(max_length=80, blank=True)
    score_explanation = models.TextField(blank=True)
    warnings = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "analyses"
        indexes = [
            models.Index(fields=["-created_at"], name="idx_analysis_created"),
        ]

    def __str__(self) -> str:
        label = self.job_title or "Target Role"
        return f"{self.resume.original_filename} vs {label} ({self.similarity_score:.1f}%)"

    @property
    def display_title(self) -> str:
        return self.job_title.strip() or "Untitled target role"

    @property
    def score_tier(self) -> str:
        """Return a CSS tier identifier matching the score thresholds."""
        if self.similarity_score >= 75:
            return "high"
        if self.similarity_score >= 50:
            return "mid"
        if self.similarity_score >= 25:
            return "low"
        return "very-low"


@receiver(post_delete, sender=Resume)
def delete_resume_file_on_record_delete(sender, instance: Resume, **kwargs) -> None:
    """Remove the stored PDF file after the owning DB transaction commits."""
    if not instance.file:
        return

    file_name = instance.file.name
    storage = instance.file.storage

    def _remove_file() -> None:
        if file_name and storage.exists(file_name):
            try:
                storage.delete(file_name)
            except OSError:
                pass

    transaction.on_commit(_remove_file)
