from decimal import Decimal

from django import forms
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from products.models import Product
from orders.models import Order, OrderItem, AdvancePayment
from .models import StaffApplication


# ==========================================
# STAFF REGISTRATION FORM
# ==========================================

class StaffRegistrationForm(forms.Form):

    full_name = forms.CharField(max_length=150)

    email = forms.EmailField(max_length=150)

    phone = forms.CharField(max_length=20)

    address = forms.CharField(
        max_length=1000,
        widget=forms.Textarea(attrs={'rows': 3})
    )

    has_previous_experience = forms.ChoiceField(
        label='Do you have previous work experience?',
        choices=[
            ('no', 'No'),
            ('yes', 'Yes'),
        ]
    )

    experience_duration = forms.IntegerField(
        min_value=1,
        max_value=600,
        required=False
    )

    experience_unit = forms.ChoiceField(
        choices=[
            ('months', 'Months'),
            ('years', 'Years'),
        ],
        required=False
    )

    experience_details = forms.CharField(
        max_length=2000,
        required=False,
        widget=forms.Textarea(attrs={'rows': 4})
    )

    password = forms.CharField(
        widget=forms.PasswordInput,
        strip=False
    )

    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
        strip=False
    )

    def clean_email(self):

        email = self.cleaned_data['email'].strip().lower()

        if (
            User.objects.filter(email__iexact=email).exists()
            or User.objects.filter(username__iexact=email).exists()
        ):
            raise forms.ValidationError(
                'This email is already registered.'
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
                    first_name=cleaned_data.get('full_name', '')
                )

                try:

                    validate_password(password, candidate)

                except ValidationError as error:

                    self.add_error('password', error)

        has_experience = (
            cleaned_data.get('has_previous_experience') == 'yes'
        )

        experience_months = 0

        if has_experience:

            duration = cleaned_data.get('experience_duration')
            unit = cleaned_data.get('experience_unit')

            if not duration:

                self.add_error(
                    'experience_duration',
                    'Please enter your experience duration.'
                )

            if not unit:

                self.add_error(
                    'experience_unit',
                    'Please select months or years.'
                )

            if duration and unit:

                experience_months = (
                    duration * 12
                    if unit == 'years'
                    else duration
                )

                if experience_months > 600:

                    self.add_error(
                        'experience_duration',
                        'Please enter a valid experience duration.'
                    )

        else:

            cleaned_data['experience_details'] = ''

        cleaned_data['experience_months'] = experience_months

        return cleaned_data


# ==========================================
# STAFF REGISTRATION VIEW
# ==========================================

@never_cache
@require_http_methods(['GET', 'POST'])
def staff_portal_register(request):

    if request.method == 'POST':

        form = StaffRegistrationForm(request.POST)

        if form.is_valid():

            data = form.cleaned_data

            try:

                with transaction.atomic():

                    user = User.objects.create_user(
                        username=data['email'],
                        email=data['email'],
                        first_name=data['full_name'],
                        password=data['password'],
                        is_staff=False,
                        is_superuser=False
                    )

                    StaffApplication.objects.create(
                        user=user,
                        full_name=data['full_name'],
                        phone=data['phone'],
                        address=data['address'],

                        has_previous_experience=(
                            data['has_previous_experience'] == 'yes'
                        ),

                        experience_months=data['experience_months'],
                        experience_details=data['experience_details'],

                        status='PENDING'
                    )

                messages.success(
                    request,
                    'Your staff application has been submitted. '
                    'Please wait for admin approval.'
                )

                return redirect('staff_portal_login')

            except IntegrityError:

                form.add_error(
                    'email',
                    'This email is already registered.'
                )

    else:

        form = StaffRegistrationForm()

    return render(
        request,
        'staff/register.html',
        {'form': form}
    )


# ==========================================
# STAFF ACCESS PERMISSION
# ==========================================

def is_approved_staff(user):

    return (
        user.is_authenticated
        and user.is_active
        and not user.is_superuser
        and not user.is_staff
        and StaffApplication.objects.filter(
            user=user,
            status='ACCEPTED'
        ).exists()
    )


# ==========================================
# STAFF PORTAL HOME
# ==========================================

@never_cache
def staff_portal_home(request):

    if is_approved_staff(request.user):

        return redirect('staff_portal_dashboard')

    return render(
        request,
        'staff/home.html'
    )


# ==========================================
# STAFF LOGIN
# ==========================================

@never_cache
@require_http_methods(['GET', 'POST'])
def staff_portal_login(request):

    if is_approved_staff(request.user):

        return redirect('staff_portal_dashboard')

    error = ''
    application_status = ''

    if request.method == 'POST':

        email = request.POST.get(
            'email', ''
        ).strip().lower()

        password = request.POST.get(
            'password', ''
        )

        user = authenticate(
            request,
            username=email,
            password=password
        )

        if (
            user is not None
            and user.is_active
            and not user.is_superuser
            and not user.is_staff
        ):

            application = StaffApplication.objects.filter(
                user=user
            ).first()

            if application:

                application_status = application.status

                if application.status == 'ACCEPTED':

                    login(request, user)

                    return redirect(
                        'staff_portal_dashboard'
                    )

                elif application.status == 'PENDING':

                    error = (
                        'Your application is pending admin approval.'
                    )

                elif application.status == 'REJECTED':

                    error = (
                        'Your staff application has been rejected.'
                    )

            else:

                error = 'Invalid email or password.'

        else:

            error = 'Invalid email or password.'

    return render(
        request,
        'staff/login.html',
        {
            'error': error,
            'application_status': application_status
        }
    )


# ==========================================
# STAFF DASHBOARD — SOLD ITEMS ENTRY
# CUSTOM / OTHER / ADVANCE
# ==========================================

@never_cache
@require_http_methods(['GET', 'POST'])
def staff_portal_dashboard(request):

    if not is_approved_staff(request.user):

        return redirect('staff_portal_login')

    application = request.user.staff_application

    error = ''

    if request.method == 'POST':

        try:

            product_ids = request.POST.getlist(
                'product_id[]'
            )

            custom_names = request.POST.getlist(
                'custom_name[]'
            )

            costs = request.POST.getlist(
                'unit_cost[]'
            )

            prices = request.POST.getlist(
                'unit_price[]'
            )

            quantities = request.POST.getlist(
                'quantity[]'
            )

            if not product_ids or len(product_ids) > 100:

                raise ValueError(
                    'Please add valid sold items.'
                )

            if not (
                len(product_ids)
                == len(custom_names)
                == len(costs)
                == len(prices)
                == len(quantities)
            ):

                raise ValueError(
                    'Invalid item information.'
                )

            with transaction.atomic():

                # ======================================
                # LOCK REGULAR PRODUCTS
                # ======================================

                special_items = {
                    'CUSTOM',
                    'OTHER',
                    'ADVANCE'
                }

                ids = {
                    int(pid)
                    for pid in product_ids
                    if pid not in special_items
                }

                locked_products = {
                    product.pk: product

                    for product in Product.objects
                    .select_for_update()
                    .filter(pk__in=ids)
                    .order_by('pk')
                }

                parsed_items = []

                advance_items = []

                required_stock = {}

                grand_total = Decimal('0.00')

                price_field = OrderItem._meta.get_field(
                    'unit_price'
                ).formfield()

                cost_field = OrderItem._meta.get_field(
                    'unit_cost'
                ).formfield()

                advance_amount_field = (
                    AdvancePayment._meta.get_field(
                        'amount'
                    ).formfield()
                )

                # ======================================
                # VALIDATE ALL ITEMS
                # ======================================

                for pid, custom, cost, price, qty in zip(
                    product_ids,
                    custom_names,
                    costs,
                    prices,
                    quantities
                ):

                    quantity = forms.IntegerField(
                        min_value=1,
                        max_value=2147483647
                    ).clean(qty)

                    # ==================================
                    # ADVANCE PAYMENT
                    # ==================================

                    if pid == 'ADVANCE':

                        advance_details = forms.CharField(
                            max_length=1000,
                            required=True
                        ).clean(custom)

                        advance_amount = (
                            advance_amount_field.clean(price)
                        )

                        if advance_amount <= 0:

                            raise ValueError(
                                'Advance amount must be greater than zero.'
                            )

                        if quantity != 1:

                            raise ValueError(
                                'Advance payment quantity must be 1.'
                            )

                        advance_cost = (
                            cost_field.clean(cost)
                            if cost.strip()
                            else Decimal('0.00')
                        )

                        if advance_cost != Decimal('0.00'):

                            raise ValueError(
                                'Advance payment cost must be zero or empty.'
                            )

                        advance_items.append((
                            advance_details,
                            advance_amount
                        ))

                        # Advance is not a completed sale.
                        # Do not include it in sales revenue,
                        # profit, quantity sold or stock changes.

                        continue

                    # ==================================
                    # REGULAR SALE PRICE
                    # ==================================

                    unit_price = price_field.clean(price)

                    if unit_price <= 0:

                        raise ValueError(
                            'Selling price must be greater than zero.'
                        )

                    product = None

                    custom_name = ''

                    # ==================================
                    # CUSTOMISED BOUQUET / BAG
                    # ==================================

                    if pid == 'CUSTOM':

                        custom_name = custom.strip()

                        if not custom_name:

                            raise ValueError(
                                'Please enter the custom item name.'
                            )

                        custom_name = forms.CharField(
                            max_length=OrderItem._meta.get_field(
                                'custom_item_name'
                            ).max_length
                        ).clean(custom_name)

                        unit_cost = (
                            cost_field.clean(cost)
                            if cost.strip()
                            else Decimal('0.00')
                        )

                    # ==================================
                    # OTHER ITEM
                    # ==================================

                    elif pid == 'OTHER':

                        other_description = custom.strip()

                        if not other_description:

                            raise ValueError(
                                'Please enter the other item description.'
                            )

                        custom_name = forms.CharField(
                            max_length=OrderItem._meta.get_field(
                                'custom_item_name'
                            ).max_length
                        ).clean(
                            f"Other: {other_description}"
                        )

                        unit_cost = (
                            cost_field.clean(cost)
                            if cost.strip()
                            else Decimal('0.00')
                        )

                    # ==================================
                    # REGULAR PRODUCT
                    # ==================================

                    else:

                        product = locked_products.get(
                            int(pid)
                        )

                        if (
                            not product
                            or not product.is_available
                            or product.is_booking_service
                        ):

                            raise ValueError(
                                'This product is unavailable for store sales.'
                            )

                        unit_cost = (
                            cost_field.clean(cost)
                            if cost.strip()
                            else product.cost_price
                        )

                        required_stock[product.pk] = (
                            required_stock.get(product.pk, 0)
                            + quantity
                        )

                        if required_stock[product.pk] > product.stock_qty:

                            raise ValueError(
                                f'Not enough stock for {product.name}.'
                            )

                    # ==================================
                    # VALIDATE PRODUCT COST
                    # ==================================

                    if unit_cost < 0:

                        raise ValueError(
                            'Cost cannot be negative.'
                        )

                    parsed_items.append((
                        product,
                        custom_name,
                        unit_cost,
                        unit_price,
                        quantity
                    ))

                    grand_total += unit_price * quantity

                # ======================================
                # VALIDATE SALES TOTAL
                # ======================================

                if parsed_items:

                    Order._meta.get_field(
                        'total_amount'
                    ).formfield().clean(grand_total)

                # ======================================
                # CUSTOMER INFORMATION
                # ======================================

                customer_name = forms.CharField(
                    max_length=Order._meta.get_field(
                        'customer_name'
                    ).max_length,
                    required=False
                ).clean(
                    request.POST.get('customer_name', '')
                ) or 'Walk-in Customer'

                phone = forms.CharField(
                    max_length=Order._meta.get_field(
                        'phone'
                    ).max_length,
                    required=False
                ).clean(
                    request.POST.get('phone', '')
                ) or 'N/A'

                notes = request.POST.get(
                    'notes', ''
                ).strip()

                order = None

                saved_advances = []

                # ======================================
                # CREATE COMPLETED STORE SALE
                # ======================================

                if parsed_items:

                    order = Order.objects.create(

                        order_type='STORE_POS',
                        sold_by=request.user,

                        delivery_type='NORMAL',

                        customer_name=customer_name,

                        phone=phone,

                        area='In-Store',

                        shipping_fee=Decimal('0.00'),

                        discount_amount=Decimal('0.00'),

                        total_amount=grand_total,

                        status='DELIVERED',

                        notes=notes
                    )

                    # ==================================
                    # SAVE SOLD ITEMS
                    # ==================================

                    for product, custom_name, cost, price, qty in parsed_items:

                        OrderItem.objects.create(

                            order=order,

                            product=product,

                            custom_item_name=custom_name,

                            quantity=qty,

                            unit_price=price,

                            unit_cost=cost
                        )

                    # ==================================
                    # UPDATE PRODUCT STOCK
                    # ==================================

                    for product_id, quantity in required_stock.items():

                        product = locked_products[product_id]

                        product.stock_qty -= quantity

                        product.sales_count += quantity

                        product.save(
                            update_fields=[
                                'stock_qty',
                                'sales_count'
                            ]
                        )

                # ======================================
                # SAVE ADVANCE PAYMENTS SEPARATELY
                # ======================================

                if advance_items:

                    advance_customer_name = forms.CharField(
                        max_length=AdvancePayment._meta.get_field(
                            'customer_name'
                        ).max_length,
                        required=False
                    ).clean(customer_name)

                    advance_phone = forms.CharField(
                        max_length=AdvancePayment._meta.get_field(
                            'phone'
                        ).max_length,
                        required=False
                    ).clean(phone)

                    for details, amount in advance_items:

                        advance = AdvancePayment.objects.create(

                            customer_name=advance_customer_name,

                            phone=advance_phone,

                            details=details,

                            amount=amount,

                            notes=notes,

                            recorded_by=request.user
                        )

                        saved_advances.append(advance)

            # ==========================================
            # SUCCESS MESSAGE
            # ==========================================

            success_messages = []

            if order is not None:

                success_messages.append(
                    f'Store sale #{order.id} saved successfully!'
                )

            if saved_advances:

                advance_total = sum(
                    (
                        advance.amount
                        for advance in saved_advances
                    ),
                    Decimal('0.00')
                )

                success_messages.append(
                    f'Advance payment of ৳{advance_total:.2f} '
                    f'saved successfully!'
                )

            messages.success(
                request,
                ' '.join(success_messages),
                extra_tags='staff_sale'
            )

            return redirect('staff_portal_dashboard')

        except (ValueError, ValidationError) as exc:

            error = str(exc)

    # ==========================================
    # AVAILABLE PRODUCTS FOR STAFF SALES
    # ==========================================

    products = [

        product

        for product in Product.objects.filter(
            is_available=True,
            stock_qty__gt=0
        ).select_related('category').order_by('name')

        if not product.is_booking_service

    ]

    my_recent_sales = (
        Order.objects.filter(
            order_type='STORE_POS',
            sold_by=request.user
        )
        .prefetch_related('items__product')
        .order_by('-created_at', '-pk')[:20]
    )

    return render(
        request,
        'staff/dashboard.html',
        {
            'application': application,
            'products': products,
            'my_recent_sales': my_recent_sales,
            'error': error
        }
    )


# ==========================================
# STAFF LOGOUT
# ==========================================

@require_POST
def staff_portal_logout(request):

    if (
        request.user.is_authenticated
        and not request.user.is_superuser
        and not request.user.is_staff
        and StaffApplication.objects.filter(
            user=request.user
        ).exists()
    ):

        logout(request)

    return redirect('staff_portal_login')