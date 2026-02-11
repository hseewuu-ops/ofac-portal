from __future__ import annotations

import secrets
import string

from django.conf import settings
from django.db import models
from django.utils import timezone


# FINAL STANDARD (LOCKED)
# Prefix: OFAC-
# Length after prefix: 8 characters
# Allowed characters: A–Z and 0–9
# Total length: 13 characters
def generate_reference_id() -> str:
    alphabet = string.ascii_uppercase + string.digits
    code = "".join(secrets.choice(alphabet) for _ in range(8))
    return f"OFAC-{code}"


class AidApplication(models.Model):
    class ApplicationType(models.TextChoices):
        INDIVIDUAL_AID = "INDIVIDUAL_AID", "Individual Aid"
        BUSINESS_LOAN = "BUSINESS_LOAN", "Business Loan"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Received"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        APPROVED = "APPROVED", "Approved"
        DENIED = "DENIED", "Denied"
        MORE_INFO = "MORE_INFO", "More Info Required"

    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    reference_id = models.CharField(
        max_length=13,
        unique=True,
        editable=False,
        db_index=True,
    )

    # Optional user link (public site can be anonymous)
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ofac_applications",
    )

    # Core intake fields (keep lightweight; full raw payload lives in form_data)
    full_name = models.CharField(max_length=200, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    application_type = models.CharField(
        max_length=30, choices=ApplicationType.choices, default=ApplicationType.INDIVIDUAL_AID
    )
    requested_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    # Raw payload from the intake form for traceability
    form_data = models.JSONField(default=dict, blank=True)

    # Decision / review
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECEIVED)
    decision_reason = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.reference_id:
            # Ensure uniqueness, retry a few times (extremely unlikely collisions, but safe)
            for _ in range(10):
                candidate = generate_reference_id()
                if not AidApplication.objects.filter(reference_id=candidate).exists():
                    self.reference_id = candidate
                    break
            else:
                # last resort
                self.reference_id = generate_reference_id()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.reference_id} — {self.full_name or 'Application'}"


class SupportTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        CLOSED = "CLOSED", "Closed"

    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    ticket_id = models.CharField(max_length=32, unique=True, editable=False, db_index=True)

    # Link to an AidApplication by reference_id for federal-style traceability
    application = models.ForeignKey(
        AidApplication,
        to_field="reference_id",
        db_column="application_reference_id",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="support_tickets",
    )

    email = models.EmailField()
    category = models.CharField(max_length=50, default="GENERAL")
    subject = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    resolution_notes = models.TextField(blank=True, default="")

    def save(self, *args, **kwargs):
        if not self.ticket_id:
            self.ticket_id = "TKT-" + "".join(
                secrets.choice(string.ascii_uppercase + string.digits) for _ in range(10)
            )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.ticket_id} — {self.subject}"


class AuditLog(models.Model):
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    # Store username string so logs survive user deletion
    actor_username = models.CharField(max_length=150, blank=True, default="")
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=50)
    entity_id = models.CharField(max_length=50)
    details = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {self.actor_username} {self.action} {self.entity_type}:{self.entity_id}"


class ReviewNote(models.Model):
    application = models.ForeignKey(AidApplication, on_delete=models.CASCADE, related_name="review_notes")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="ofac_review_notes"
    )
    note = models.TextField()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        who = getattr(self.author, "username", "staff")
        return f"Note by {who} on {self.application.reference_id}"
