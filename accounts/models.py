from django.db import models
from django.contrib.auth.models import User


class Membership(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='membership'
    )

    phone = models.CharField(max_length=20)

    address = models.TextField(blank=True)

    fee_paid = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0.00
    )

    discount_percent = models.PositiveIntegerField(
        default=10
    )

    is_approved = models.BooleanField(
        default=False
    )

    is_declined = models.BooleanField(
        default=False
    )

    requested_at = models.DateTimeField(
        auto_now_add=True
    )

    approved_at = models.DateTimeField(
        blank=True,
        null=True
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(
                    is_approved=True,
                    is_declined=True
                ),
                name='membership_valid_approval_status'
            )
        ]

    @property
    def application_status(self):

        if self.is_approved:
            return 'CONFIRMED'

        if self.is_declined:
            return 'DECLINED'

        return 'PENDING'

    def __str__(self):

        return (
            f"{self.user.username} - "
            f"{self.application_status.title()}"
        )


# ==========================================
# STAFF APPLICATION
# ==========================================

class StaffApplication(models.Model):

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='staff_application'
    )

    full_name = models.CharField(max_length=150)

    phone = models.CharField(max_length=20)

    address = models.TextField()

    has_previous_experience = models.BooleanField(
        default=False
    )

    experience_months = models.PositiveIntegerField(
        default=0
    )

    experience_details = models.TextField(
        blank=True
    )

    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default='PENDING'
    )

    applied_at = models.DateTimeField(
        auto_now_add=True
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.full_name} - {self.status}"