from django.urls import path

from . import views as v

urlpatterns = [
    path("reports/", v.ReportCreateView.as_view(), name="report-create"),
    path("moderation/reports/", v.ReportQueueView.as_view(), name="moderation-reports"),
    path("moderation/reports/<uuid:report_id>/resolve/", v.ReportResolveView.as_view(), name="moderation-resolve"),
    path("admin/dashboard/", v.DashboardView.as_view(), name="admin-dashboard"),
    path("admin/audit/", v.AuditView.as_view(), name="admin-audit"),
    path("admin/settings/", v.SettingsView.as_view(), name="admin-settings"),
    path("manage/import/preview/", v.ImportPreviewView.as_view(), name="import-preview"),
    path("manage/import/apply/", v.ImportApplyView.as_view(), name="import-apply"),
    path("manage/generate/", v.GenerateView.as_view(), name="generate"),
    path("manage/exercise-metadata/", v.MetadataView.as_view(), name="exercise-metadata"),
]
