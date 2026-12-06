from django.urls import path

from . import views as v

urlpatterns = [
    path("exercises/", v.CatalogView.as_view(), name="exercise-catalog"),
    path("exercises/<uuid:exercise_id>/workspace/", v.WorkspaceView.as_view(), name="exercise-workspace"),
    path("exercises/<uuid:exercise_id>/draft/", v.DraftView.as_view(), name="exercise-draft"),
    path("exercises/<uuid:exercise_id>/time/", v.TimeView.as_view(), name="exercise-time"),
    path("exercises/<uuid:exercise_id>/runs/", v.RunView.as_view(), name="exercise-run"),
    path("exercises/<uuid:exercise_id>/submit/", v.SubmitView.as_view(), name="exercise-submit"),
    path("submissions/<uuid:submission_id>/", v.SubmissionDetailView.as_view(), name="submission-detail"),
    path("manage/exercises/", v.ManageListView.as_view(), name="manage-exercises"),
    path("manage/exercises/<uuid:exercise_id>/", v.ManageDetailView.as_view(), name="manage-exercise"),
    path("manage/exercises/<uuid:exercise_id>/status/", v.ManageStatusView.as_view(), name="manage-exercise-status"),
    path("manage/exercises/<uuid:exercise_id>/active/", v.ManageActiveView.as_view(), name="manage-exercise-active"),
    path("manage/exercises/<uuid:exercise_id>/tests/", v.TestFileListView.as_view(), name="manage-tests"),
    path("manage/exercises/<uuid:exercise_id>/verify/", v.VerifySolutionView.as_view(), name="manage-verify"),
    path("manage/exercises/<uuid:exercise_id>/submissions/", v.ExerciseSubmissionsView.as_view(), name="manage-submissions"),
    path("manage/exercises/<uuid:exercise_id>/students/<uuid:student_id>/reopen/", v.ReopenView.as_view(), name="manage-reopen"),
    path("manage/exercises/<uuid:exercise_id>/live/", v.LiveView.as_view(), name="manage-live"),
    path("manage/tests/<uuid:test_id>/", v.TestFileDetailView.as_view(), name="manage-test"),
]
