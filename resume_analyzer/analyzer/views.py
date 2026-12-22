from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Max, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import RegisterForm, ResumeAnalysisForm
from .models import Analysis, Resume, sanitize_original_filename
from .services.resume_matcher import analyze_resume
from .services.skill_extractor import group_skills_by_category


def home_view(request: HttpRequest) -> HttpResponse:
    """Public landing page explaining the AI Resume Analyzer."""
    return render(request, "analyzer/home.html")


def register_view(request: HttpRequest) -> HttpResponse:
    """Create a new user account and sign the user in."""
    if request.user.is_authenticated:
        return redirect("analyzer:dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                f"Welcome, {user.username}! Your account is ready. Upload a PDF resume to get started.",
            )
            return redirect("analyzer:dashboard")
    else:
        form = RegisterForm()

    return render(request, "registration/register.html", {"form": form})


@login_required
def dashboard_view(request: HttpRequest) -> HttpResponse:
    """Personalized dashboard summarizing the authenticated user's analyses."""
    user_analyses = Analysis.objects.select_related("resume").filter(
        resume__user=request.user
    )

    stats = user_analyses.aggregate(
        avg_score=Avg("similarity_score"),
        best_score=Max("similarity_score"),
    )
    total_analyses = user_analyses.count()
    total_resumes = Resume.objects.filter(user=request.user).count()
    recent_analyses = list(user_analyses[:5])

    context = {
        "total_analyses": total_analyses,
        "total_resumes": total_resumes,
        "avg_score": round(stats["avg_score"], 1) if stats["avg_score"] is not None else None,
        "best_score": round(stats["best_score"], 1) if stats["best_score"] is not None else None,
        "recent_analyses": recent_analyses,
    }
    return render(request, "analyzer/dashboard.html", context)


@login_required
def analyze_view(request: HttpRequest) -> HttpResponse:
    """Upload a PDF resume, paste a job description, and run analysis."""
    if request.method == "POST":
        form = ResumeAnalysisForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = form.cleaned_data["resume_file"]
            job_title = form.cleaned_data["job_title"]
            job_description = form.cleaned_data["job_description"]
            extraction = form.extraction_result

            try:
                result = analyze_resume(
                    resume_text=extraction.text,
                    job_description=job_description,
                )
                combined_warnings = list(extraction.warnings) + list(result.warnings)

                # Reset stream pointer before Django writes the file to media storage.
                if hasattr(uploaded_file, "seek"):
                    uploaded_file.seek(0)

                with transaction.atomic():
                    resume = Resume.objects.create(
                        user=request.user,
                        file=uploaded_file,
                        original_filename=sanitize_original_filename(uploaded_file.name),
                        extracted_text=extraction.text,
                        page_count=extraction.page_count,
                    )
                    analysis = Analysis.objects.create(
                        resume=resume,
                        job_title=job_title,
                        job_description=job_description,
                        similarity_score=result.similarity_score,
                        skill_match_score=result.skill_match_score,
                        matched_skills=result.matched_skills,
                        missing_skills=result.missing_skills,
                        resume_only_skills=result.resume_only_skills,
                        recommendations=result.recommendations,
                        top_matching_terms=result.top_matching_terms,
                        score_label=result.score_label,
                        score_explanation=result.score_explanation,
                        warnings=combined_warnings,
                    )
            except Exception:
                messages.error(
                    request,
                    "Something went wrong while analyzing your resume. "
                    "Please try again with a different PDF or job description.",
                )
                return render(
                    request,
                    "analyzer/analyze.html",
                    {
                        "form": form,
                        "max_upload_mb": getattr(settings, "MAX_RESUME_UPLOAD_MB", 5),
                    },
                    status=500,
                )

            messages.success(request, "Analysis complete. Review your results below.")
            return redirect("analyzer:analysis_detail", pk=analysis.pk)
    else:
        form = ResumeAnalysisForm()

    return render(
        request,
        "analyzer/analyze.html",
        {
            "form": form,
            "max_upload_mb": getattr(settings, "MAX_RESUME_UPLOAD_MB", 5),
        },
    )


@login_required
def analysis_list_view(request: HttpRequest) -> HttpResponse:
    """Paginated history list of the logged-in user's analyses with search."""
    queryset = Analysis.objects.select_related("resume").filter(
        resume__user=request.user
    )

    search_query = (request.GET.get("q") or "").strip()
    if search_query:
        queryset = queryset.filter(
            Q(job_title__icontains=search_query)
            | Q(resume__original_filename__icontains=search_query)
        )

    sort_param = request.GET.get("sort", "newest")
    sort_map = {
        "newest": "-created_at",
        "oldest": "created_at",
        "score_desc": "-similarity_score",
        "score_asc": "similarity_score",
    }
    queryset = queryset.order_by(sort_map.get(sort_param, "-created_at"))

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "analyzer/analysis_list.html",
        {
            "page_obj": page_obj,
            "search_query": search_query,
            "current_sort": sort_param if sort_param in sort_map else "newest",
            "total_count": queryset.count(),
        },
    )


@login_required
def analysis_detail_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Detailed view of a single saved analysis, restricted to its owner."""
    analysis = get_object_or_404(
        Analysis.objects.select_related("resume"),
        pk=pk,
        resume__user=request.user,
    )

    matched_by_category = group_skills_by_category(analysis.matched_skills or [])
    missing_by_category = group_skills_by_category(analysis.missing_skills or [])
    extra_by_category = group_skills_by_category(analysis.resume_only_skills or [])

    context = {
        "analysis": analysis,
        "matched_by_category": matched_by_category,
        "missing_by_category": missing_by_category,
        "extra_by_category": extra_by_category,
        "matched_count": len(analysis.matched_skills or []),
        "missing_count": len(analysis.missing_skills or []),
        "extra_count": len(analysis.resume_only_skills or []),
    }
    return render(request, "analyzer/analysis_detail.html", context)


@login_required
def analysis_delete_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Confirm and delete a user's analysis (and its orphaned resume file)."""
    analysis = get_object_or_404(
        Analysis.objects.select_related("resume"),
        pk=pk,
        resume__user=request.user,
    )
    resume = analysis.resume
    other_analyses_count = resume.analyses.exclude(pk=analysis.pk).count()
    will_delete_resume = other_analyses_count == 0

    if request.method == "POST":
        filename = resume.original_filename
        with transaction.atomic():
            analysis.delete()
            if will_delete_resume:
                resume.delete()
        messages.success(
            request,
            f'Deleted analysis for "{filename}"'
            + (" along with its stored PDF." if will_delete_resume else "."),
        )
        return redirect("analyzer:analysis_list")

    return render(
        request,
        "analyzer/analysis_confirm_delete.html",
        {
            "analysis": analysis,
            "will_delete_resume": will_delete_resume,
        },
    )
