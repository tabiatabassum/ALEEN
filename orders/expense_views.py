from datetime import date, timedelta
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import BusinessExpense
from .views import is_aleen_admin


# ==========================================
# BUSINESS EXPENSE FORM
# ==========================================

class BusinessExpenseForm(forms.ModelForm):

    class Meta:
        model = BusinessExpense

        fields = [
            'category',
            'title',
            'amount',
            'expense_date',
            'paid_to',
            'description',
        ]

        widgets = {
            'expense_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'type': 'date'}
            ),

            'amount': forms.NumberInput(
                attrs={
                    'min': '0.01',
                    'step': '0.01',
                    'placeholder': 'Enter amount'
                }
            ),

            'title': forms.TextInput(
                attrs={
                    'placeholder': 'Expense title'
                }
            ),

            'paid_to': forms.TextInput(
                attrs={
                    'placeholder': 'Staff / Supplier / Company'
                }
            ),

            'description': forms.Textarea(
                attrs={
                    'rows': 3,
                    'placeholder': 'Additional expense details'
                }
            ),
        }


# ==========================================
# ADMIN BUSINESS EXPENSE MANAGEMENT
# ==========================================

@never_cache
@user_passes_test(
    is_aleen_admin,
    login_url='staff_login'
)
@require_http_methods(['GET', 'POST'])
def business_expenses(request, expense_id=None):

    today = timezone.localdate()
    month_start = today.replace(day=1)
    year_start = today.replace(month=1, day=1)

    editing_expense = None

    if expense_id is not None:
        editing_expense = get_object_or_404(
            BusinessExpense,
            pk=expense_id
        )

    # ======================================
    # ADD / EDIT EXPENSE
    # ======================================

    if request.method == 'POST':

        form = BusinessExpenseForm(
            request.POST,
            instance=editing_expense
        )

        if form.is_valid():

            expense = form.save(commit=False)

            if editing_expense is None:
                expense.recorded_by = request.user

            expense.save()

            if editing_expense is not None:
                messages.success(
                    request,
                    'Expense updated successfully.'
                )
            else:
                messages.success(
                    request,
                    'New expense recorded successfully.'
                )

            return redirect('business_expenses')

    else:

        form = BusinessExpenseForm(
            instance=editing_expense
        )

    # ======================================
    # DATE FILTER
    # ======================================

    period = request.GET.get('period', 'month')
    start_date = month_start
    end_date = today
    filter_error = None

    if period == 'today':

        start_date = today
        end_date = today

    elif period == 'week':

        start_date = today - timedelta(
            days=6
        )

    elif period == 'month':

        start_date = month_start

    elif period == 'year':

        start_date = year_start

    elif period == 'custom':

        try:

            start_date = date.fromisoformat(
                request.GET.get('start_date', '')
            )

            end_date = date.fromisoformat(
                request.GET.get('end_date', '')
            )

            if start_date > end_date:
                raise ValueError

        except ValueError:

            start_date = month_start
            end_date = today

            filter_error = (
                'Please select a valid date range.'
            )

    else:

        period = 'month'

    # ======================================
    # EXPENSE HISTORY
    # ======================================

    all_expenses = BusinessExpense.objects.all()

    filtered_expenses = all_expenses.filter(
        expense_date__range=[
            start_date,
            end_date
        ]
    )

    if filter_error:
        filtered_expenses = all_expenses.none()

    # ======================================
    # SUMMARY CALCULATION
    # ======================================

    def calculate_total(queryset):

        return queryset.aggregate(
            total=Sum('amount')
        )['total'] or Decimal('0.00')

    today_expenses = calculate_total(
        all_expenses.filter(expense_date=today)
    )

    monthly_queryset = all_expenses.filter(
        expense_date__range=[
            month_start,
            today
        ]
    )

    monthly_expenses = calculate_total(
        monthly_queryset
    )

    monthly_salary = calculate_total(
        monthly_queryset.filter(
            category='STAFF_SALARY'
        )
    )

    monthly_shipping = calculate_total(
        monthly_queryset.filter(
            category__in=[
                'FLOWER_TRANSPORT',
                'DELIVERY',
            ]
        )
    )

    total_expenses = calculate_total(
        filtered_expenses
    )

    expense_count = filtered_expenses.count()

    # ======================================
    # CATEGORY-WISE BREAKDOWN
    # ======================================

    category_breakdown = list(
        filtered_expenses.values('category')
        .annotate(total=Sum('amount'))
        .order_by('-total')
    )

    category_names = dict(
        BusinessExpense.CATEGORY_CHOICES
    )

    for item in category_breakdown:

        item['category_name'] = category_names.get(
            item['category'],
            item['category']
        )

    # ======================================
    # PAGINATION
    # ======================================

    paginator = Paginator(
        filtered_expenses.select_related(
            'recorded_by'
        ).order_by('-expense_date', '-created_at', '-pk'),
        25
    )

    expenses = paginator.get_page(
        request.GET.get('page')
    )

    # ======================================
    # TEMPLATE CONTEXT
    # ======================================

    context = {
        'form': form,
        'expenses': expenses,
        'editing_expense': editing_expense,

        'today_expenses': today_expenses,
        'monthly_expenses': monthly_expenses,
        'monthly_salary': monthly_salary,
        'monthly_shipping': monthly_shipping,

        'total_expenses': total_expenses,
        'expense_count': expense_count,
        'category_breakdown': category_breakdown,

        'period': period,
        'start_date': start_date,
        'end_date': end_date,
        'filter_error': filter_error,
        'today': today,
    }

    return render(
        request,
        'orders/business_expenses.html',
        context
    )


# ==========================================
# DELETE EXPENSE — ADMIN ONLY
# ==========================================

@never_cache
@user_passes_test(
    is_aleen_admin,
    login_url='staff_login'
)
@require_http_methods(['POST'])
def delete_business_expense(request, expense_id):

    expense = get_object_or_404(
        BusinessExpense,
        pk=expense_id
    )

    expense.delete()

    messages.success(
        request,
        'Expense deleted successfully.'
    )

    return redirect('business_expenses')