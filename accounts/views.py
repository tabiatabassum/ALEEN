from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core import signing
from django.db import transaction, IntegrityError
from django.http import Http404
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from urllib.parse import urlencode

from .models import Membership


User = get_user_model()


# ==========================================
# CHECK APPROVED MEMBERSHIP
# ==========================================

def is_approved_member(user):

    if (
        not user.is_authenticated
        or not user.is_active
        or user.is_staff
        or user.is_superuser
    ):
        return False

    return Membership.objects.filter(
        user_id=user.pk,
        is_approved=True,
        is_declined=False
    ).exists()


# ==========================================
# MEMBERSHIP REGISTRATION FORM
# ==========================================

class MembershipRegistrationForm(forms.Form):

    customer_name = forms.CharField(
        max_length=150,
        label='Full Name'
    )

    email = forms.EmailField(
        max_length=150,
        label='Email Address'
    )

    phone = forms.CharField(
        max_length=20,
        label='Phone Number'
    )

    address = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={'rows': 3}),
        label='Address'
    )

    password = forms.CharField(
        widget=forms.PasswordInput,
        label='Password',
        strip=False
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
        label='Confirm Password',
        strip=False
    )

    def clean_email(self):

        email = self.cleaned_data['email'].strip().lower()

        if (
            User.objects.filter(email__iexact=email).exists()
            or User.objects.filter(username__iexact=email).exists()
        ):
            raise forms.ValidationError(
                'An account already exists. Please use Membership Login.'
            )

        return email

    def clean(self):

        cleaned_data = super().clean()

        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password:

            if password != confirm_password:

                self.add_error(
                    'confirm_password',
                    'Passwords do not match.'
                )

            else:

                candidate = User(
                    username=cleaned_data.get('email', ''),
                    email=cleaned_data.get('email', ''),
                    first_name=cleaned_data.get('customer_name', '')
                )

                try:

                    validate_password(
                        password,
                        user=candidate
                    )

                except ValidationError as error:

                    self.add_error('password', error)

        return cleaned_data


# ==========================================
# PRIVATE MEMBERSHIP STATUS LINK
# ==========================================

def membership_status_url(membership):

    token = signing.dumps(
        membership.pk,
        salt='aleen.membership-status.v1'
    )

    url = reverse('membership_status')

    return f"{url}?{urlencode({'token': token})}"


# ==========================================
# CUSTOMER MEMBERSHIP REGISTRATION
# ==========================================

@never_cache
@require_http_methods(['GET', 'POST'])
def membership_register(request):

    if is_approved_member(request.user):
        return redirect('membership_login')

    if request.method == 'POST':

        form = MembershipRegistrationForm(request.POST)

        if form.is_valid():

            try:

                with transaction.atomic():

                    email = form.cleaned_data['email']

                    user = User.objects.create_user(
                        username=email,
                        email=email,
                        first_name=form.cleaned_data['customer_name'],
                        password=form.cleaned_data['password'],
                        is_staff=False,
                        is_superuser=False
                    )

                    membership = Membership.objects.create(
                        user=user,
                        phone=form.cleaned_data['phone'],
                        address=form.cleaned_data['address'],
                        is_approved=False,
                        is_declined=False
                    )

                return redirect(
                    membership_status_url(membership)
                )

            except IntegrityError:

                form.add_error(
                    'email',
                    'An account already exists. Please use Membership Login.'
                )

    else:

        form = MembershipRegistrationForm()

    return render(
        request,
        'accounts/membership_register.html',
        {'form': form}
    )


# ==========================================
# CUSTOMER MEMBERSHIP LOGIN
# ==========================================

@never_cache
@require_http_methods(['GET', 'POST'])
def membership_login(request):

    error_message = ''
    email = ''

    if request.method == 'POST':

        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        if not email or not password:

            error_message = 'Please enter your email and password.'

        else:

            matching_users = list(
                User.objects.filter(
                    email__iexact=email
                )[:2]
            )

            user = None

            if len(matching_users) == 1:

                user = authenticate(
                    request,
                    username=matching_users[0].get_username(),
                    password=password
                )

            if (
                user is not None
                and user.is_active
                and not user.is_staff
                and not user.is_superuser
            ):

                membership = Membership.objects.filter(
                    user=user
                ).first()

                if membership:

                    if is_approved_member(user):

                        login(request, user)

                        return redirect('/')

                    return redirect(
                        membership_status_url(membership)
                    )

            error_message = 'Invalid email or password.'

    return render(
        request,
        'accounts/membership_login.html',
        {
            'error_message': error_message,
            'email': email,
            'is_member': is_approved_member(request.user),
        }
    )


# ==========================================
# CUSTOMER MEMBERSHIP APPLICATION STATUS
# ==========================================

@never_cache
@require_http_methods(['GET'])
def membership_status(request):

    token = request.GET.get('token', '')

    try:

        membership_id = signing.loads(
            token,
            salt='aleen.membership-status.v1'
        )

    except signing.BadSignature:

        raise Http404('Membership application not found.')

    membership = get_object_or_404(
        Membership.objects.select_related('user'),
        pk=membership_id
    )

    response = render(
        request,
        'accounts/membership_status.html',
        {'membership': membership}
    )

    response['Referrer-Policy'] = 'no-referrer'

    return response


# ==========================================
# CUSTOMER MEMBERSHIP LOGOUT
# ==========================================

@require_POST
def membership_logout(request):

    if (
        request.user.is_authenticated
        and not request.user.is_staff
        and not request.user.is_superuser
    ):
        logout(request)

    return redirect('/')
@never_cache
@require_http_methods(['GET'])
def membership_home(request):

    if is_approved_member(request.user):
        return redirect('membership_login')

    return render(
        request,
        'accounts/membership_home.html'
    )