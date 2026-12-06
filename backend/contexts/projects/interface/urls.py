from django.urls import path

from . import views as v

urlpatterns = [
    path("projects/", v.ProjectListView.as_view(), name="projects"),
    path("projects/<uuid:project_id>/", v.ProjectDetailView.as_view(), name="project"),
    path("projects/<uuid:project_id>/publish/", v.PublishView.as_view(), name="project-publish"),
    path("projects/<uuid:project_id>/hide/", v.HideView.as_view(), name="project-hide"),
    path("projects/<uuid:project_id>/star/", v.StarView.as_view(), name="project-star"),
    path("projects/<uuid:project_id>/feedback/", v.FeedbackListView.as_view(), name="project-feedback"),
    path("projects/feedback/<uuid:feedback_id>/", v.FeedbackDetailView.as_view(), name="project-feedback-detail"),
]
