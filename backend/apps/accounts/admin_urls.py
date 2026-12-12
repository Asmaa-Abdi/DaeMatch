from django.urls import path

from .admin_api import (
    AdminAnalyticsView,
    AdminApplicationListView,
    AdminJobDeleteView,
    AdminJobListView,
    AdminOverviewView,
    AdminUserListView,
    AdminUserStatusView,
)

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("analytics/", AdminAnalyticsView.as_view(), name="admin-analytics"),
    path("users/", AdminUserListView.as_view(), name="admin-users"),
    path("users/<int:user_id>/<str:action>/", AdminUserStatusView.as_view(), name="admin-user-status"),
    path("jobs/", AdminJobListView.as_view(), name="admin-jobs"),
    path("jobs/<int:job_id>/", AdminJobDeleteView.as_view(), name="admin-job-delete"),
    path("applications/", AdminApplicationListView.as_view(), name="admin-applications"),
]
