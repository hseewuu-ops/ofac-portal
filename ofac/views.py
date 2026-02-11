from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.mail import send_mail
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .models import AidApplication, SupportTicket, AuditLog, ReviewNote


def home(request: HttpRequest) -> HttpResponse:
    return render(request, "ofac/home.html")


def programs(request: HttpRequest) -> HttpResponse:
    return render(request, "ofac/programs.html")


def _normalize_reference_id(raw: str) -> str:
    return (raw or "").strip().upper()


def apply(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        # Minimal intake - store full payload for traceability
        payload = dict(request.POST.items())

        full_name = payload.get("full_name", "").strip()
        email = payload.get("email", "").strip()
        application_type = payload.get("application_type", "INDIVIDUAL_AID").strip() or "INDIVIDUAL_AID"
        requested_amount = payload.get("requested_amount") or None

        app = AidApplication.objects.create(
            applicant=request.user if request.user.is_authenticated else None,
            full_name=full_name,
            email=email,
            application_type=application_type,
            requested_amount=requested_amount,
            form_data=payload,
            status=AidApplication.Status.RECEIVED,
        )

        # Friendly success message (display with space, store with hyphen)
        messages.success(
            request,
            f"Submission received. Your Reference ID is {app.reference_id.replace('-', ' ')}.",
        )

        return redirect(reverse("ofac:status") + f"?ref={app.reference_id}")

    return render(request, "ofac/apply.html")


def status(request: HttpRequest) -> HttpResponse:
    # If redirected after submit, we may have ?ref=OFAC-XXXXXXXX
    initial_ref = _normalize_reference_id(request.GET.get("ref", ""))

    if request.method == "POST":
        ref = _normalize_reference_id(request.POST.get("reference_id", ""))

        if not ref.startswith("OFAC-") or len(ref) != 13:
            messages.error(request, "Invalid reference ID format. Use OFAC-XXXXXXXX.")
            return redirect("ofac:status")

        application = AidApplication.objects.filter(reference_id=ref).first()
        if not application:
            messages.error(request, "No application found for that reference ID.")
            return redirect("ofac:status")

        return render(
            request,
            "ofac/status.html",
            {
                "result": application,
                "prefill_ref": ref,
            },
        )

    # GET
    return render(request, "ofac/status.html", {"prefill_ref": initial_ref})


def support(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        payload = dict(request.POST.items())
        email = payload.get("email", "").strip()
        subject = payload.get("subject", "").strip()
        message_text = payload.get("message", "").strip()
        ref = _normalize_reference_id(payload.get("reference_id", ""))

        linked_app = None
        if ref:
            if not ref.startswith("OFAC-") or len(ref) != 13:
                messages.error(request, "Invalid reference ID format. Use OFAC-XXXXXXXX.")
                return redirect("ofac:support")
            linked_app = AidApplication.objects.filter(reference_id=ref).first()
            if not linked_app:
                messages.error(request, "No application found for that reference ID.")
                return redirect("ofac:support")

        ticket = SupportTicket.objects.create(
            email=email,
            subject=subject,
            message=message_text,
            application=linked_app,
            category=payload.get("category", "GENERAL"),
            status=SupportTicket.Status.OPEN,
        )

        messages.success(
            request,
            f"Support ticket submitted. Ticket ID: {ticket.ticket_id}.",
        )

        return redirect("ofac:support")

    return render(request, "ofac/support.html")


def terms(request: HttpRequest) -> HttpResponse:
    return render(request, "ofac/terms.html")


def privacy(request: HttpRequest) -> HttpResponse:
    return render(request, "ofac/privacy.html")


def accessibility(request: HttpRequest) -> HttpResponse:
    return render(request, "ofac/accessibility.html")


# --- Admin-style review actions (in-admin UI handled via admin.py) ---
def is_staff(user) -> bool:
    return bool(user and user.is_authenticated and user.is_staff)


@login_required
@user_passes_test(is_staff)
def admin_add_review_note(request: HttpRequest, reference_id: str) -> HttpResponse:
    app = get_object_or_404(AidApplication, reference_id=reference_id)
    if request.method == "POST":
        note = (request.POST.get("note") or "").strip()
        if note:
            ReviewNote.objects.create(application=app, author=request.user, note=note)
            AuditLog.objects.create(
                actor_username=getattr(request.user, "username", ""),
                action="ADD_REVIEW_NOTE",
                entity_type="AidApplication",
                entity_id=app.reference_id,
                details={"note": note[:500]},
            )
            messages.success(request, "Review note saved.")
        return redirect("admin:ofac_aidapplication_change", app.id)
    return redirect("admin:ofac_aidapplication_change", app.id)
