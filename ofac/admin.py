from __future__ import annotations

from django.contrib import admin
from django.contrib.admin.helpers import ActionForm
from django.contrib import messages
from django import forms
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

from .models import AidApplication, SupportTicket, AuditLog, ReviewNote


def _actor_username(request) -> str:
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        return getattr(user, "username", "") or getattr(user, "email", "") or "staff"
    return "system"


def log_action(*, actor: str, action: str, entity_type: str, entity_id: str, details: dict | None = None):
    AuditLog.objects.create(
        actor_username=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details or {},
    )


class DecisionActionForm(ActionForm):
    review_note = forms.CharField(
        required=False,
        label="Decision note (optional)",
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Reason / conditions / internal note…"}),
    )


def _send_decision_email(application: AidApplication, decision: str):
    # Email goes to applicant's email in form_data (public submissions) or user's email if present.
    to_email = None
    if application.applicant and getattr(application.applicant, "email", ""):
        to_email = application.applicant.email
    to_email = application.form_data.get("email") or to_email
    if not to_email:
        return False  # no email to send to

    subject = f"OFAC Notice — Application {application.reference_id} — {decision}"
    ctx = {"app": application, "decision": decision}
    body = render_to_string("ofac/emails/decision_email.txt", ctx)

    send_mail(
        subject=subject,
        message=body,
        from_email=None,  # use DEFAULT_FROM_EMAIL if set
        recipient_list=[to_email],
        fail_silently=True,  # demo-safe; replace with False in production
    )
    return True


class ReviewNoteInline(admin.TabularInline):
    model = ReviewNote
    extra = 0
    fields = ("created_at", "author", "note")
    readonly_fields = ("created_at",)


@admin.register(AidApplication)
class AidApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "reference_id",
        "status",
        "created_at",
    )

    list_filter = ("status", "created_at")
    search_fields = ("reference_id",)
    readonly_fields = ("reference_id", "created_at")
    list_filter = ("status", "application_type", "created_at")
    search_fields = ("ticket_id", "application__reference_id", "email", "subject", "message")
    ordering = ("-created_at",)
    readonly_fields = ("reference_id", "created_at", "updated_at")
    inlines = [ReviewNoteInline]
    actions = ["mark_under_review", "mark_approved", "mark_rejected"]

    @admin.action(description="Mark selected applications as UNDER REVIEW")
    def mark_under_review(self, request, queryset):
        actor = _actor_username(request)
        updated = 0
        for app in queryset:
            if app.status != AidApplication.Status.UNDER_REVIEW:
                app.status = AidApplication.Status.UNDER_REVIEW
                app.save(update_fields=["status", "updated_at"])
                log_action(
                    actor=actor,
                    action="STATUS_CHANGED",
                    entity_type="AidApplication",
                    entity_id=app.reference_id,
                    details={"to": app.status},
                )
                updated += 1
        self.message_user(request, f"Updated {updated} application(s).", level=messages.SUCCESS)

    @admin.action(description="Approve selected applications (sends applicant email when possible)")
    def mark_approved(self, request, queryset):
        actor = _actor_username(request)
        updated = 0
        emailed = 0
        for app in queryset:
            if app.status != AidApplication.Status.APPROVED:
                app.status = AidApplication.Status.APPROVED
                app.save(update_fields=["status", "updated_at"])
                log_action(
                    actor=actor,
                    action="STATUS_CHANGED",
                    entity_type="AidApplication",
                    entity_id=app.reference_id,
                    details={"to": app.status},
                )
                updated += 1
            if _send_decision_email(app, "APPROVED"):
                emailed += 1
        self.message_user(
            request,
            f"Approved {updated} application(s). Email sent for {emailed} (if email existed).",
            level=messages.SUCCESS,
        )

    @admin.action(description="Reject selected applications (sends applicant email when possible)")
    def mark_rejected(self, request, queryset):
        actor = _actor_username(request)
        updated = 0
        emailed = 0
        for app in queryset:
            if app.status != AidApplication.Status.REJECTED:
                app.status = AidApplication.Status.REJECTED
                app.save(update_fields=["status", "updated_at"])
                log_action(
                    actor=actor,
                    action="STATUS_CHANGED",
                    entity_type="AidApplication",
                    entity_id=app.reference_id,
                    details={"to": app.status},
                )
                updated += 1
            if _send_decision_email(app, "DENIED"):
                emailed += 1
        self.message_user(
            request,
            f"Rejected {updated} application(s). Email sent for {emailed} (if email existed).",
            level=messages.WARNING,
        )


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    @admin.display(description="Application Ref")
    def application_ref(self, obj):
        # For FK with to_field=reference_id, obj.application_id stores the ref string
        return obj.application_id or ""

    list_display = ("ticket_id", "category", "subject", "email", "application_ref", "status", "created_at")
    list_filter = ("status", "category", "created_at")
    search_fields = ("email", "subject", "message")
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_username", "action", "entity_type", "entity_id")
    list_filter = ("action", "entity_type", "created_at")
    search_fields = ("actor_username", "action", "entity_type", "entity_id", "details")
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)
