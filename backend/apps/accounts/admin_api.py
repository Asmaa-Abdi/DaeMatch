from datetime import timedelta
from typing import Any, cast

from django.contrib.admin.models import CHANGE, DELETION, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Count, Min, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsPlatformAdmin
from apps.jobs.models import Job, JobApplication

User = get_user_model()


def _display_name(user):
    user_obj = cast(Any, user)
    return user_obj.company_name or user.get_full_name() or user.username


def _log_admin_action(request, obj, action_flag, message):
    LogEntry.objects.log_action(
        user_id=request.user.pk,
        content_type_id=ContentType.objects.get_for_model(obj, for_concrete_model=False).pk,
        object_id=obj.pk,
        object_repr=str(obj)[:200],
        action_flag=action_flag,
        change_message=message,
    )


def _date_series(days):
    today = timezone.localdate()
    return [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]


def _trend(queryset, field, days=None):
    if days is None:
        first_value = queryset.aggregate(first=Min(field))["first"]
        if first_value is None:
            days = 30
        else:
            first_date = timezone.localtime(first_value).date()
            days = max((timezone.localdate() - first_date).days + 1, 1)
    dates = _date_series(days)
    values = {day: queryset.filter(**{f"{field}__date": day}).count() for day in dates}
    return [{"date": day.isoformat(), "count": values[day]} for day in dates]


def _activity(limit=12):
    entries = list(LogEntry.objects.select_related("user").order_by("-action_time")[:limit])
    results = []
    for entry in entries:
        entry_obj = cast(Any, entry)
        content_type = entry.content_type
        results.append({
            "id": entry.pk,
            "action": entry_obj.get_action_flag_display(),
            "message": entry.change_message or entry.object_repr,
            "object_type": content_type.model if content_type is not None else None,
            "object_repr": entry.object_repr,
            "admin_username": entry.user.username if entry_obj.user_id else "system",
            "created_at": entry.action_time,
        })
    return results


class AdminOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        now = timezone.now()
        today = timezone.localdate()
        period = request.query_params.get("period", "30").strip().lower()
        if period not in {"7", "30", "90", "all"}:
            return Response({"detail": "period must be one of 7, 30, 90, or all."}, status=status.HTTP_400_BAD_REQUEST)
        period_days = None if period == "all" else int(period)
        week_start = today - timedelta(days=6)
        month_start = today - timedelta(days=29)
        users = User.objects.all()
        jobs = Job.objects.all()
        applications = JobApplication.objects.all()
        user_model = cast(Any, User)
        period_start = None if period_days is None else today - timedelta(days=period_days - 1)
        period_filter = {} if period_start is None else {"date_joined__date__gte": period_start, "date_joined__date__lte": today}
        return Response({
            "metrics": {
                "total_users": users.count(),
                "developers": users.filter(role=user_model.Role.DEVELOPER).count(),
                "employers": users.filter(role=user_model.Role.EMPLOYER).count(),
                "registrations_today": users.filter(date_joined__date=today).count(),
                "registrations_this_week": users.filter(date_joined__date__gte=week_start, date_joined__date__lte=today).count(),
                "registrations_this_month": users.filter(date_joined__date__gte=month_start, date_joined__date__lte=today).count(),
                "registrations_in_period": users.filter(**period_filter).count(),
                "total_jobs": jobs.count(),
                "total_applications": applications.count(),
            },
            "trends": {
                "registrations": _trend(users, "date_joined", period_days),
                "jobs": _trend(jobs, "created_at", period_days),
                "applications": _trend(applications, "applied_at", period_days),
            },
            "period": period,
            "website_analytics": {
                "available": False,
                "provider": None,
                "message": "No website analytics provider is configured.",
            },
            "recent_activity": _activity(),
            "generated_at": now,
        })


class AdminAnalyticsView(AdminOverviewView):
    pass


class AdminUserListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        queryset = User.objects.annotate(
            jobs_count=Count("jobs", distinct=True),
            applications_count=Count("job_applications", distinct=True),
        ).order_by("-date_joined")
        search = request.query_params.get("search", "").strip()
        role = request.query_params.get("role", "").strip()
        account_status = request.query_params.get("status", "").strip()
        user_model = cast(Any, User)
        if search:
            queryset = queryset.filter(Q(username__icontains=search) | Q(email__icontains=search) | Q(company_name__icontains=search))
        if role in {user_model.Role.DEVELOPER, user_model.Role.EMPLOYER}:
            queryset = queryset.filter(role=role)
        if account_status == "active":
            queryset = queryset.filter(is_active=True)
        elif account_status == "suspended":
            queryset = queryset.filter(is_active=False)
        try:
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 50)
            page = max(int(request.query_params.get("page", 1)), 1)
        except (TypeError, ValueError):
            return Response({"detail": "page and page_size must be positive integers."}, status=status.HTTP_400_BAD_REQUEST)
        total = queryset.count()
        rows = list(queryset[(page - 1) * page_size:page * page_size])
        results = []
        for user in rows:
            user_obj = cast(Any, user)
            results.append({
                "id": user.pk,
                "username": user.username,
                "email": user.email,
                "display_name": _display_name(user),
                "role": user_obj.role,
                "location": user_obj.location,
                "is_active": user.is_active,
                "is_admin": bool(user.is_staff or user.is_superuser),
                "date_joined": user.date_joined,
                "jobs_count": user_obj.jobs_count,
                "applications_count": user_obj.applications_count,
            })
        return Response({
            "count": total,
            "page": page,
            "page_size": page_size,
            "results": results,
        })


class AdminUserStatusView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def post(self, request, user_id, action):
        if action not in {"suspend", "reactivate"}:
            return Response({"detail": "Unsupported account action."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            user = User.objects.select_for_update().filter(pk=user_id).first()
            if user is None:
                return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)
            if user.pk == request.user.pk:
                return Response({"detail": "You cannot change your own admin account status."}, status=status.HTTP_400_BAD_REQUEST)
            if user.is_staff or user.is_superuser:
                return Response({"detail": "Admin accounts must be managed outside this user action."}, status=status.HTTP_400_BAD_REQUEST)
            next_active = action == "reactivate"
            if user.is_active == next_active:
                return Response({"detail": f"User is already {'active' if next_active else 'suspended'}."}, status=status.HTTP_400_BAD_REQUEST)
            user.is_active = next_active
            user.save(update_fields=["is_active"])
            _log_admin_action(request, user, CHANGE, f"Account {'reactivated' if next_active else 'suspended'} by admin.")
        return Response({"id": user.pk, "is_active": user.is_active})


class AdminJobListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        queryset = Job.objects.select_related("employer").annotate(applicant_count=Count("applications", distinct=True)).order_by("-created_at")
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(description__icontains=search) | Q(employer__username__icontains=search) | Q(employer__company_name__icontains=search))
        results = []
        for job in queryset[:100]:
            job_obj = cast(Any, job)
            results.append({
                "id": job.pk,
                "title": job.title,
                "description": job.description,
                "employer_id": job_obj.employer_id,
                "employer_name": _display_name(job.employer),
                "location_type": job.location_type,
                "created_at": job.created_at,
                "application_count": job_obj.applicant_count,
            })
        return Response({
            "count": queryset.count(),
            "results": results,
        })


class AdminJobDeleteView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def delete(self, request, job_id):
        with transaction.atomic():
            job = Job.objects.select_for_update().select_related("employer").filter(pk=job_id).first()
            if job is None:
                return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)
            title = job.title
            _log_admin_action(request, job, DELETION, "Job removed by admin.")
            job.delete()
        return Response({"detail": f"Job '{title}' was removed."})


class AdminApplicationListView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    def get(self, request):
        queryset = JobApplication.objects.select_related("job", "job__employer", "applicant").order_by("-applied_at")
        search = request.query_params.get("search", "").strip()
        status_filter = request.query_params.get("status", "").strip()
        if search:
            queryset = queryset.filter(Q(job__title__icontains=search) | Q(applicant__username__icontains=search) | Q(applicant__email__icontains=search) | Q(job__employer__company_name__icontains=search))
        if status_filter in {choice for choice, _label in JobApplication.Status.choices}:
            queryset = queryset.filter(status=status_filter)
        results = []
        for application in queryset[:100]:
            app_obj = cast(Any, application)
            results.append({
                "id": application.pk,
                "job_id": app_obj.job_id,
                "job_title": application.job.title,
                "employer_name": _display_name(application.job.employer),
                "applicant_id": app_obj.applicant_id,
                "applicant_username": application.applicant.username,
                "applicant_email": application.applicant.email,
                "status": application.status,
                "applied_at": application.applied_at,
            })
        return Response({
            "count": queryset.count(),
            "results": results,
        })