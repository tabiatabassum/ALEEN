from django.contrib import admin
from django.contrib.auth.models import User
from django import forms
from django.utils import timezone
from django.utils.html import format_html

from .models import Membership, StaffApplication


# ==========================================
# CUSTOMER MEMBERSHIP ADMIN FORM
# ==========================================

class MembershipAdminForm(forms.ModelForm):

    application_decision = forms.ChoiceField(
        label='Membership Decision',
        choices=[
            ('PENDING', 'Pending Approval'),
            ('CONFIRMED', 'Confirm Membership'),
            ('DECLINED', 'Decline Membership'),
        ],
        widget=forms.RadioSelect,
        initial='PENDING'
    )

    class Meta:
        model = Membership
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk:
            self.fields['application_decision'].initial = (
                self.instance.application_status
            )

    def clean(self):

        cleaned_data = super().clean()

        user = cleaned_data.get('user')
        decision = cleaned_data.get('application_decision')

        if user and decision == 'CONFIRMED':

            if (
                user.is_staff
                or user.is_superuser
                or StaffApplication.objects.filter(user=user).exists()
            ):
                raise forms.ValidationError(
                    'Membership is only for customer accounts.'
                )

            if not user.email.strip():
                raise forms.ValidationError(
                    'The customer must have an email address.'
                )

            if User.objects.filter(
                email__iexact=user.email
            ).exclude(pk=user.pk).exists():

                raise forms.ValidationError(
                    'This email is already used by another account.'
                )

            if not user.is_active or not user.has_usable_password():
                raise forms.ValidationError(
                    'The customer must have an active account with a valid password.'
                )

        return cleaned_data


# ==========================================
# CUSTOMER MEMBERSHIP ADMIN
# ==========================================

@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):

    form = MembershipAdminForm

    list_display = (
        'id',
        'customer_name',
        'customer_email',
        'phone',
        'membership_status',
        'requested_at',
        'approved_at',
    )

    list_filter = (
        'is_approved',
        'is_declined',
        'requested_at',
        'approved_at',
    )

    search_fields = (
        'user__username',
        'user__first_name',
        'user__last_name',
        'user__email',
        'phone',
    )

    list_select_related = ('user',)

    readonly_fields = (
        'customer_name',
        'customer_email',
        'membership_status',
        'requested_at',
        'approved_at',
    )

    ordering = ('-requested_at',)

    fieldsets = (

        ('Customer Information', {
            'fields': (
                'user',
                'customer_name',
                'customer_email',
                'phone',
                'address',
            )
        }),

        ('Membership Decision', {
            'fields': (
                'membership_status',
                'application_decision',
                'fee_paid',
            )
        }),

        ('Application Information', {
            'fields': (
                'requested_at',
                'approved_at',
            )
        }),
    )

    @admin.display(description='Customer Name')
    def customer_name(self, obj):

        if not obj or not obj.user_id:
            return '-'

        return obj.user.get_full_name() or obj.user.username

    @admin.display(description='Email Address')
    def customer_email(self, obj):

        if not obj or not obj.user_id:
            return '-'

        return obj.user.email

    @admin.display(description='Membership Status')
    def membership_status(self, obj):

        if not obj:
            return 'Pending Approval'

        if obj.is_approved:
            return format_html(
                '<span style="color:green;font-weight:600;">{}</span>',
                'Confirmed'
            )

        if obj.is_declined:
            return format_html(
                '<span style="color:red;font-weight:600;">{}</span>',
                'Declined'
            )

        return format_html(
            '<span style="color:#D97706;font-weight:600;">{}</span>',
            'Pending Approval'
        )

    def save_model(self, request, obj, form, change):

        decision = form.cleaned_data['application_decision']
        previously_approved = obj.is_approved

        obj.is_approved = decision == 'CONFIRMED'
        obj.is_declined = decision == 'DECLINED'

        if obj.is_approved and (
            not previously_approved or not obj.approved_at
        ):
            obj.approved_at = timezone.now()

        super().save_model(request, obj, form, change)


# ==========================================
# STAFF APPLICATION ADMIN FORM
# ==========================================

class StaffApplicationAdminForm(forms.ModelForm):

    application_decision = forms.ChoiceField(
        label='Staff Application Decision',
        choices=[
            ('PENDING', 'Pending Approval'),
            ('ACCEPTED', 'Accept Staff Application'),
            ('REJECTED', 'Reject Staff Application'),
        ],
        widget=forms.RadioSelect,
        initial='PENDING'
    )

    class Meta:
        model = StaffApplication
        fields = '__all__'

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        if self.instance.pk:
            self.fields['application_decision'].initial = (
                self.instance.status
            )

    def clean(self):

        cleaned_data = super().clean()

        decision = cleaned_data.get('application_decision')

        if self.instance.pk and decision == 'ACCEPTED':

            user = self.instance.user

            if user.is_superuser or user.is_staff:

                raise forms.ValidationError(
                    'This account has administrative privileges.'
                )

            if Membership.objects.filter(user=user).exists():

                raise forms.ValidationError(
                    'This account is already registered as a customer member.'
                )

            if not user.email.strip():

                raise forms.ValidationError(
                    'The staff applicant must have an email address.'
                )

            if User.objects.filter(
                email__iexact=user.email
            ).exclude(pk=user.pk).exists():

                raise forms.ValidationError(
                    'This email is already used by another account.'
                )

            if not user.is_active or not user.has_usable_password():

                raise forms.ValidationError(
                    'The staff applicant must have an active account with a valid password.'
                )

        return cleaned_data


# ==========================================
# STAFF APPLICATION ADMIN
# ==========================================

@admin.register(StaffApplication)
class StaffApplicationAdmin(admin.ModelAdmin):

    form = StaffApplicationAdminForm

    list_display = (
        'id',
        'full_name',
        'staff_email',
        'phone',
        'has_previous_experience',
        'experience_duration',
        'application_status',
        'applied_at',
        'reviewed_at',
    )

    list_filter = (
        'status',
        'has_previous_experience',
        'applied_at',
        'reviewed_at',
    )

    search_fields = (
        'full_name',
        'user__email',
        'user__username',
        'phone',
    )

    list_select_related = ('user',)

    ordering = ('-applied_at',)

    readonly_fields = (
        'user',
        'full_name',
        'staff_email',
        'phone',
        'address',
        'has_previous_experience',
        'experience_duration',
        'experience_details',
        'application_status',
        'applied_at',
        'reviewed_at',
    )

    fieldsets = (

        ('Staff Personal Information', {

            'fields': (
                'user',
                'full_name',
                'staff_email',
                'phone',
                'address',
            )
        }),

        ('Previous Work Experience', {

            'fields': (
                'has_previous_experience',
                'experience_duration',
                'experience_details',
            )
        }),

        ('Staff Application Decision', {

            'fields': (
                'application_status',
                'application_decision',
            )
        }),

        ('Application Information', {

            'fields': (
                'applied_at',
                'reviewed_at',
            )
        }),
    )

    @admin.display(description='Email Address')
    def staff_email(self, obj):

        if not obj or not obj.user_id:
            return '-'

        return obj.user.email


    @admin.display(description='Experience Duration')
    def experience_duration(self, obj):

        if not obj or not obj.has_previous_experience:
            return 'No Previous Experience'

        years, months = divmod(
            obj.experience_months, 12
        )

        duration = []

        if years:
            duration.append(
                f"{years} Year{'s' if years != 1 else ''}"
            )

        if months:
            duration.append(
                f"{months} Month{'s' if months != 1 else ''}"
            )

        return ' '.join(duration) or '0 Months'


    @admin.display(description='Application Status')
    def application_status(self, obj):

        if obj and obj.status == 'ACCEPTED':

            return format_html(
                '<span style="color:green;font-weight:600;">{}</span>',
                'Accepted'
            )

        if obj and obj.status == 'REJECTED':

            return format_html(
                '<span style="color:red;font-weight:600;">{}</span>',
                'Rejected'
            )

        return format_html(
            '<span style="color:#D97706;font-weight:600;">{}</span>',
            'Pending Approval'
        )


    def save_model(self, request, obj, form, change):

        decision = form.cleaned_data['application_decision']

        previous_status = obj.status

        obj.status = decision

        if decision == 'PENDING':

            obj.reviewed_at = None

        elif previous_status != decision or not obj.reviewed_at:

            obj.reviewed_at = timezone.now()

        super().save_model(request, obj, form, change)


    def has_add_permission(self, request):

        return False


    def has_delete_permission(self, request, obj=None):

        return False