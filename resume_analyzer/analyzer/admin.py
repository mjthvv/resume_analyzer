from django.contrib import admin

from .models import Analysis, Resume


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "user", "page_count", "uploaded_at")
    list_filter = ("uploaded_at",)
    search_fields = ("original_filename", "user__username", "user__email")
    readonly_fields = ("uploaded_at", "page_count")
    # Do not expose full extracted resume text unnecessarily in the admin UI.
    exclude = ("extracted_text",)


@admin.register(Analysis)
class AnalysisAdmin(admin.ModelAdmin):
    list_display = (
        "display_title",
        "resume_filename",
        "owner_username",
        "similarity_score",
        "skill_match_score",
        "created_at",
    )
    list_filter = ("created_at", "score_label")
    search_fields = ("job_title", "resume__original_filename", "resume__user__username")
    readonly_fields = (
        "created_at",
        "similarity_score",
        "skill_match_score",
        "matched_skills",
        "missing_skills",
        "resume_only_skills",
        "recommendations",
        "top_matching_terms",
        "score_label",
        "score_explanation",
        "warnings",
    )
    # Keep admin focused on metadata rather than dumping raw resume text.
    fields = (
        "resume",
        "job_title",
        "similarity_score",
        "skill_match_score",
        "score_label",
        "score_explanation",
        "matched_skills",
        "missing_skills",
        "recommendations",
        "top_matching_terms",
        "warnings",
        "created_at",
    )

    @admin.display(description="Resume", ordering="resume__original_filename")
    def resume_filename(self, obj: Analysis) -> str:
        return obj.resume.original_filename

    @admin.display(description="User", ordering="resume__user__username")
    def owner_username(self, obj: Analysis) -> str:
        return obj.resume.user.username
