from django.urls import path

from . import views

app_name = "analyzer"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("register/", views.register_view, name="register"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("analyze/", views.analyze_view, name="analyze"),
    path("analyses/", views.analysis_list_view, name="analysis_list"),
    path("analyses/<int:pk>/", views.analysis_detail_view, name="analysis_detail"),
    path(
        "analyses/<int:pk>/delete/",
        views.analysis_delete_view,
        name="analysis_delete",
    ),
]
