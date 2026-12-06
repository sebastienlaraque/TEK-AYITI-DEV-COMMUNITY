from django.urls import path

from . import views as v

urlpatterns = [
    path("learning/tree/", v.TreeView.as_view(), name="learning-tree"),
    path("learning/progress/", v.MyProgressView.as_view(), name="learning-progress"),
    path("learning/leaderboard/", v.LeaderboardView.as_view(), name="learning-leaderboard"),
    path("manage/folders/", v.FolderListView.as_view(), name="manage-folders"),
    path("manage/folders/<uuid:folder_id>/", v.FolderDetailView.as_view(), name="manage-folder"),
    path("manage/exercises/<uuid:exercise_id>/folder/", v.PlacementView.as_view(), name="manage-exercise-folder"),
    path("tracking/students/", v.StudentsView.as_view(), name="tracking-students"),
    path("tracking/students/<uuid:student_id>/", v.StudentDetailView.as_view(), name="tracking-student"),
    path("tracking/teachers/", v.TeachersView.as_view(), name="tracking-teachers"),
]
