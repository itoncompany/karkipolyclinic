import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from Accounting.forms import BillingLineItemFormSet, BillingRecordForm
from Accounting.models import BillingRecord
from Accounting.utils import accounting_tables_ready
from MainApps.models import SiteSettings


SOURCE_VISUALS = {
    'patient_ticket': {
        'badge_class': 'bg-primary-subtle text-primary',
        'chart_color': '#2563eb',
    },
    'appointment': {
        'badge_class': 'bg-info-subtle text-info',
        'chart_color': '#0891b2',
    },
    'laboratory': {
        'badge_class': 'bg-warning-subtle text-warning',
        'chart_color': '#f59e0b',
    },
    'pharmacy': {
        'badge_class': 'bg-success-subtle text-success',
        'chart_color': '#16a34a',
    },
    'inpatient': {
        'badge_class': 'bg-dark-subtle text-dark',
        'chart_color': '#475569',
    },
}


# ─── HELPERS ────────────────────────────────────────────────────

def _get_patient_or_redirect(request):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'patient':
        messages.error(request, 'Access denied. Patient account required.')
        return None, redirect('/')

    patient = getattr(request.user, 'patient_profile', None)
    if patient is None:
        messages.error(request, 'Patient profile not found.')
        return None, redirect('/')

    return patient, None


def _require_admin(request):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'admin':
        messages.error(request, 'Access denied. Admin account required.')
        return redirect('/')
    return None


def _invoice_queryset(patient):
    return BillingRecord.objects.filter(patient=patient).select_related(
        'doctor',
        'doctor__user',
        'appointment',
        'lab_booking',
        'pharmacy_order',
    ).prefetch_related('items')


def _get_site_settings():
    return SiteSettings.objects.first()


def _apply_invoice_search(queryset, query):
    if not query:
        return queryset

    return queryset.filter(
        Q(invoice_number__icontains=query)
        | Q(patient_number__icontains=query)
        | Q(reference_number__icontains=query)
        | Q(title__icontains=query)
        | Q(provider_name__icontains=query)
    )


def _build_source_summary(source_counts, source_revenue):
    summary = []
    for source_type, label in BillingRecord.SOURCE_CHOICES:
        visual = SOURCE_VISUALS.get(source_type, {})
        summary.append(
            {
                'code': source_type,
                'label': label,
                'count': source_counts.get(source_type, 0),
                'revenue': float(source_revenue.get(source_type, 0) or 0),
                'badge_class': visual.get('badge_class', 'bg-secondary-subtle text-secondary'),
                'chart_color': visual.get('chart_color', '#64748b'),
            }
        )
    return summary


# ─── PDF HELPERS ────────────────────────────────────────────────

def _draw_clinic_header(pdf, site_info, heading):
    _, height = A4
    y = height - 25 * mm
    text_x = 20 * mm

    if site_info and getattr(site_info, 'logo', None):
        try:
            pdf.drawImage(
                ImageReader(site_info.logo.path),
                20 * mm,
                y - 18 * mm,
                width=22 * mm,
                height=22 * mm,
                preserveAspectRatio=True,
                mask='auto',
            )
            text_x = 48 * mm
        except Exception:
            text_x = 20 * mm

    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(text_x, y, site_info.site_name if site_info else 'Karki Polyclinic')
    y -= 8 * mm

    pdf.setFont('Helvetica', 10)
    if site_info and site_info.address:
        pdf.drawString(text_x, y, site_info.address[:95])
        y -= 5 * mm

    contact_parts = []
    if site_info and site_info.phone:
        contact_parts.append(f'Phone: {site_info.phone}')
    if site_info and site_info.email:
        contact_parts.append(f'Email: {site_info.email}')
    if site_info and site_info.emergency_phone:
        contact_parts.append(f'Emergency: {site_info.emergency_phone}')

    if contact_parts:
        pdf.drawString(text_x, y, ' | '.join(contact_parts)[:110])
        y -= 8 * mm
    else:
        y -= 3 * mm

    pdf.setFont('Helvetica-Bold', 15)
    pdf.drawString(20 * mm, y, heading)
    return y - 10 * mm


def _draw_invoice_pdf(pdf, billing_record):
    site_info = _get_site_settings()
    y = _draw_clinic_header(pdf, site_info, 'Hospital Billing Invoice')

    pdf.setTitle(billing_record.invoice_number)
    pdf.setFont('Helvetica', 10)
    invoice_meta = [
        ('Invoice Number', billing_record.invoice_number),
        ('Patient ID', billing_record.patient_number or '-'),
        ('Reference', billing_record.reference_number or '-'),
        ('Invoice Date', billing_record.date.strftime('%d %b %Y')),
        ('Service Date', billing_record.service_date.strftime('%d %b %Y') if billing_record.service_date else '-'),
        ('Status', billing_record.get_payment_status_display()),
        ('Source', billing_record.source_label),
    ]
    for label, value in invoice_meta:
        pdf.drawString(20 * mm, y, f'{label}: {value}')
        y -= 6 * mm

    y -= 3 * mm
    pdf.setFont('Helvetica-Bold', 11)
    pdf.drawString(20 * mm, y, 'Patient Information')
    y -= 7 * mm
    pdf.setFont('Helvetica', 10)
    pdf.drawString(20 * mm, y, f'Name: {billing_record.patient.display_name}')
    y -= 6 * mm
    pdf.drawString(20 * mm, y, f'Provider: {billing_record.display_provider}')
    y -= 6 * mm
    if billing_record.patient.phone_number:
        pdf.drawString(20 * mm, y, f'Contact: {billing_record.patient.phone_number}')
        y -= 6 * mm

    y -= 4 * mm
    pdf.setFont('Helvetica-Bold', 10)
    pdf.drawString(20 * mm, y, 'Description')
    pdf.drawString(125 * mm, y, 'Qty')
    pdf.drawString(145 * mm, y, 'Unit Price')
    pdf.drawString(175 * mm, y, 'Amount')
    y -= 5 * mm
    pdf.line(20 * mm, y, 195 * mm, y)
    y -= 7 * mm

    pdf.setFont('Helvetica', 10)
    for item in billing_record.items.all():
        if y < 35 * mm:
            pdf.showPage()
            y = _draw_clinic_header(pdf, site_info, 'Hospital Billing Invoice')
            pdf.setFont('Helvetica-Bold', 10)
            pdf.drawString(20 * mm, y, 'Description')
            pdf.drawString(125 * mm, y, 'Qty')
            pdf.drawString(145 * mm, y, 'Unit Price')
            pdf.drawString(175 * mm, y, 'Amount')
            y -= 5 * mm
            pdf.line(20 * mm, y, 195 * mm, y)
            y -= 7 * mm
            pdf.setFont('Helvetica', 10)
        pdf.drawString(20 * mm, y, item.description[:55])
        pdf.drawRightString(138 * mm, y, str(item.quantity))
        pdf.drawRightString(170 * mm, y, f'NPR {item.unit_price}')
        pdf.drawRightString(195 * mm, y, f'NPR {item.line_total}')
        y -= 7 * mm

    y -= 4 * mm
    pdf.line(120 * mm, y, 195 * mm, y)
    y -= 7 * mm
    pdf.drawRightString(170 * mm, y, 'Subtotal')
    pdf.drawRightString(195 * mm, y, f'NPR {billing_record.subtotal}')
    y -= 6 * mm
    pdf.drawRightString(170 * mm, y, 'Tax')
    pdf.drawRightString(195 * mm, y, f'NPR {billing_record.tax_amount}')
    y -= 6 * mm
    pdf.drawRightString(170 * mm, y, 'Discount')
    pdf.drawRightString(195 * mm, y, f'NPR {billing_record.discount_amount}')
    y -= 8 * mm
    pdf.setFont('Helvetica-Bold', 11)
    pdf.drawRightString(170 * mm, y, 'Total')
    pdf.drawRightString(195 * mm, y, f'NPR {billing_record.total_amount}')
    y -= 10 * mm

    pdf.setFont('Helvetica', 9)
    pdf.drawString(
        20 * mm,
        y,
        f'This invoice was generated for patient {billing_record.patient_number or billing_record.patient.display_name}.',
    )
    if billing_record.notes:
        y -= 6 * mm
        pdf.drawString(20 * mm, y, f'Notes: {billing_record.notes[:85]}')


def _draw_statement_pdf(pdf, patient, billing_records, query):
    width, height = A4
    site_info = _get_site_settings()
    y = height - 25 * mm

    pdf.setTitle(f'{patient.unique_identifier}_statement')
    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(20 * mm, y, site_info.site_name if site_info else 'Karki Polyclinic')
    y -= 10 * mm

    pdf.setFont('Helvetica-Bold', 15)
    pdf.drawString(20 * mm, y, 'Patient Billing Statement')
    y -= 10 * mm

    pdf.setFont('Helvetica', 10)
    pdf.drawString(20 * mm, y, f'Patient: {patient.display_name}')
    y -= 6 * mm
    pdf.drawString(20 * mm, y, f'Patient ID: {patient.unique_identifier}')
    y -= 6 * mm
    if query:
        pdf.drawString(20 * mm, y, f'Filter: {query}')
        y -= 6 * mm
    pdf.drawString(20 * mm, y, f'Total Invoices: {billing_records.count()}')
    y -= 10 * mm

    pdf.setFont('Helvetica-Bold', 10)
    pdf.drawString(20 * mm, y, 'Invoice')
    pdf.drawString(62 * mm, y, 'Type')
    pdf.drawString(100 * mm, y, 'Date')
    pdf.drawString(125 * mm, y, 'Status')
    pdf.drawRightString(195 * mm, y, 'Amount')
    y -= 5 * mm
    pdf.line(20 * mm, y, 195 * mm, y)
    y -= 7 * mm
    pdf.setFont('Helvetica', 10)

    for record in billing_records:
        if y < 30 * mm:
            pdf.showPage()
            y = height - 25 * mm
            pdf.setFont('Helvetica', 10)
        pdf.drawString(20 * mm, y, record.invoice_number)
        pdf.drawString(62 * mm, y, record.source_label[:18])
        pdf.drawString(100 * mm, y, record.date.strftime('%d %b %Y'))
        pdf.drawString(125 * mm, y, record.get_payment_status_display())
        pdf.drawRightString(195 * mm, y, f'NPR {record.total_amount}')
        y -= 7 * mm

    y -= 6 * mm
    total_due = billing_records.aggregate(total=Sum('total_amount')).get('total') or 0
    pdf.setFont('Helvetica-Bold', 11)
    pdf.drawRightString(170 * mm, y, 'Statement Total')
    pdf.drawRightString(195 * mm, y, f'NPR {total_due}')


# ─── PATIENT-FACING VIEWS ──────────────────────────────────────

@login_required(login_url='/auth/patient/login/')
def patient_invoices(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    billing_ready = accounting_tables_ready()
    query = request.GET.get('q', '').strip()
    billing_records = _apply_invoice_search(_invoice_queryset(patient), query) if billing_ready else []
    if not billing_ready:
        messages.warning(request, 'Billing reports will appear here after the accounting database tables are available.')

    context = {
        'patients': patient,
        'billing_records': billing_records,
        'billing_ready': billing_ready,
        'query': query,
        'sidebar_active': 'billing',
    }
    return render(request, 'accounting/patient-invoices.html', context)


@login_required(login_url='/auth/patient/login/')
def invoice_detail(request, invoice_number):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    if not accounting_tables_ready():
        messages.warning(request, 'Billing details are not available until the accounting database tables are set up.')
        return redirect('Accounting:patient-invoices')

    billing_record = get_object_or_404(_invoice_queryset(patient), invoice_number=invoice_number)
    context = {
        'patients': patient,
        'billing_record': billing_record,
        'sidebar_active': 'billing',
    }
    return render(request, 'accounting/invoice-detail.html', context)


@login_required(login_url='/auth/patient/login/')
def download_invoice_pdf(request, invoice_number):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    if not accounting_tables_ready():
        messages.warning(request, 'Invoice downloads are not available until the accounting database tables are set up.')
        return redirect('Accounting:patient-invoices')

    billing_record = get_object_or_404(_invoice_queryset(patient), invoice_number=invoice_number)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _draw_invoice_pdf(pdf, billing_record)
    pdf.showPage()
    pdf.save()
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{billing_record.download_filename}"'
    return response


@login_required(login_url='/auth/patient/login/')
def download_patient_statement_pdf(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    if not accounting_tables_ready():
        messages.warning(request, 'Statement downloads are not available until the accounting database tables are set up.')
        return redirect('Accounting:patient-invoices')

    query = request.GET.get('q', '').strip()
    billing_records = _apply_invoice_search(_invoice_queryset(patient), query)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _draw_statement_pdf(pdf, patient, billing_records, query)
    pdf.showPage()
    pdf.save()
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{patient.unique_identifier}_billing_statement.pdf"'
    return response


# ─── ADMIN ACCOUNTING DASHBOARD ────────────────────────────────

def _all_billing_qs():
    return BillingRecord.objects.select_related(
        'patient', 'patient__user', 'doctor', 'doctor__user',
    ).prefetch_related('items')


@login_required(login_url='/auth/admin/login/')
def accounting_dashboard(request):
    deny = _require_admin(request)
    if deny:
        return deny

    if not accounting_tables_ready():
        messages.warning(request, 'Accounting tables are not available yet. Please run migrations.')
        return render(request, 'accounting/dashboard.html', {'billing_ready': False})

    today = timezone.localdate()
    all_records = BillingRecord.objects.all()

    # Summary stats
    total_revenue = all_records.filter(payment_status='paid').aggregate(t=Sum('total_amount'))['t'] or Decimal('0.00')
    total_pending = all_records.filter(payment_status='pending').aggregate(t=Sum('total_amount'))['t'] or Decimal('0.00')
    total_cancelled = all_records.filter(payment_status='cancelled').aggregate(t=Sum('total_amount'))['t'] or Decimal('0.00')
    today_revenue = all_records.filter(payment_status='paid', date=today).aggregate(t=Sum('total_amount'))['t'] or Decimal('0.00')

    # Counts by source
    source_counts = dict(
        all_records.values_list('source_type').annotate(c=Count('id')).values_list('source_type', 'c')
    )

    # Revenue by source (paid only)
    source_revenue = dict(
        all_records.filter(payment_status='paid')
        .values_list('source_type')
        .annotate(t=Sum('total_amount'))
        .values_list('source_type', 't')
    )

    # Monthly revenue for last 12 months
    from datetime import timedelta
    twelve_months_ago = today.replace(day=1) - timedelta(days=365)
    monthly_data = (
        all_records.filter(payment_status='paid', date__gte=twelve_months_ago)
        .extra(select={'month': "strftime('%%Y-%%m', date)"})
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )
    monthly_labels = [m['month'] for m in monthly_data]
    monthly_values = [float(m['total']) for m in monthly_data]

    # Payment status counts for pie chart
    status_counts = dict(
        all_records.values_list('payment_status').annotate(c=Count('id')).values_list('payment_status', 'c')
    )

    # Recent records
    recent_records = _all_billing_qs().order_by('-created_at')[:10]

    context = {
        'billing_ready': True,
        'total_revenue': total_revenue,
        'total_pending': total_pending,
        'total_cancelled': total_cancelled,
        'today_revenue': today_revenue,
        'total_invoices': all_records.count(),
        'paid_count': status_counts.get('paid', 0),
        'pending_count': status_counts.get('pending', 0),
        'cancelled_count': status_counts.get('cancelled', 0),
        'source_counts': source_counts,
        'source_revenue': {k: float(v) for k, v in source_revenue.items()},
        'monthly_labels': monthly_labels,
        'monthly_values': monthly_values,
        'status_counts': status_counts,
        'recent_records': recent_records,
        # For source charts
        'appointment_revenue': float(source_revenue.get('appointment', 0)),
        'laboratory_revenue': float(source_revenue.get('laboratory', 0)),
        'pharmacy_revenue': float(source_revenue.get('pharmacy', 0)),
        'appointment_count': source_counts.get('appointment', 0),
        'laboratory_count': source_counts.get('laboratory', 0),
        'pharmacy_count': source_counts.get('pharmacy', 0),
    }
    return render(request, 'accounting/dashboard.html', context)


# ─── BILLING LIST (ADMIN) ──────────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def billing_list(request):
    deny = _require_admin(request)
    if deny:
        return deny

    if not accounting_tables_ready():
        messages.warning(request, 'Accounting tables are not available yet.')
        return redirect('Accounting:accounting-dashboard')

    records = _all_billing_qs()
    query = request.GET.get('q', '').strip()
    source_filter = request.GET.get('source', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if query:
        records = records.filter(
            Q(invoice_number__icontains=query)
            | Q(patient_number__icontains=query)
            | Q(title__icontains=query)
            | Q(provider_name__icontains=query)
            | Q(patient__user__first_name__icontains=query)
            | Q(patient__user__last_name__icontains=query)
        )
    if source_filter:
        records = records.filter(source_type=source_filter)
    if status_filter:
        records = records.filter(payment_status=status_filter)

    records = records.order_by('-created_at')

    context = {
        'records': records,
        'query': query,
        'source_filter': source_filter,
        'status_filter': status_filter,
    }
    return render(request, 'accounting/billing-list.html', context)


# ─── CREATE BILLING (COUNTER BILLING) ──────────────────────────

@login_required(login_url='/auth/admin/login/')
def create_billing(request):
    deny = _require_admin(request)
    if deny:
        return deny

    if not accounting_tables_ready():
        messages.warning(request, 'Accounting tables are not available yet.')
        return redirect('Accounting:accounting-dashboard')

    if request.method == 'POST':
        form = BillingRecordForm(request.POST)
        formset = BillingLineItemFormSet(request.POST)
        if form.is_valid():
            billing_record = form.save(commit=False)
            billing_record.patient_number = billing_record.patient.unique_identifier
            billing_record.save()
            formset.instance = billing_record
            if formset.is_valid():
                formset.save()
                # Recalculate subtotal from line items
                subtotal = billing_record.items.aggregate(t=Sum('line_total'))['t'] or Decimal('0.00')
                billing_record.subtotal = subtotal
                billing_record.total_amount = subtotal + billing_record.tax_amount - billing_record.discount_amount
                billing_record.save(update_fields=['subtotal', 'total_amount', 'updated_at'])
                messages.success(request, f'Invoice {billing_record.invoice_number} created successfully!')
                return redirect('Accounting:billing-detail', invoice_number=billing_record.invoice_number)
            else:
                messages.error(request, 'Please correct the line item errors.')
        else:
            messages.error(request, 'Please correct the errors below.')
            formset = BillingLineItemFormSet(request.POST)
    else:
        form = BillingRecordForm()
        formset = BillingLineItemFormSet()

    return render(request, 'accounting/create-billing.html', {
        'form': form,
        'formset': formset,
    })


# ─── EDIT BILLING ──────────────────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def edit_billing(request, invoice_number):
    deny = _require_admin(request)
    if deny:
        return deny

    if not accounting_tables_ready():
        messages.warning(request, 'Accounting tables are not available yet.')
        return redirect('Accounting:accounting-dashboard')

    billing_record = get_object_or_404(BillingRecord, invoice_number=invoice_number)

    if request.method == 'POST':
        form = BillingRecordForm(request.POST, instance=billing_record)
        formset = BillingLineItemFormSet(request.POST, instance=billing_record)
        if form.is_valid() and formset.is_valid():
            billing_record = form.save()
            formset.save()
            # Recalculate
            subtotal = billing_record.items.aggregate(t=Sum('line_total'))['t'] or Decimal('0.00')
            billing_record.subtotal = subtotal
            billing_record.total_amount = subtotal + billing_record.tax_amount - billing_record.discount_amount
            billing_record.save(update_fields=['subtotal', 'total_amount', 'updated_at'])
            messages.success(request, f'Invoice {billing_record.invoice_number} updated successfully!')
            return redirect('Accounting:billing-detail', invoice_number=billing_record.invoice_number)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BillingRecordForm(instance=billing_record)
        formset = BillingLineItemFormSet(instance=billing_record)

    return render(request, 'accounting/edit-billing.html', {
        'form': form,
        'formset': formset,
        'billing_record': billing_record,
    })


# ─── DELETE BILLING ─────────────────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def delete_billing(request, invoice_number):
    deny = _require_admin(request)
    if deny:
        return deny

    billing_record = get_object_or_404(BillingRecord, invoice_number=invoice_number)
    if request.method == 'POST':
        inv = billing_record.invoice_number
        billing_record.delete()
        messages.success(request, f'Invoice {inv} deleted successfully!')
    return redirect('Accounting:billing-list')


# ─── BILLING DETAIL (ADMIN) ────────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def billing_detail_admin(request, invoice_number):
    deny = _require_admin(request)
    if deny:
        return deny

    if not accounting_tables_ready():
        messages.warning(request, 'Accounting tables are not available yet.')
        return redirect('Accounting:accounting-dashboard')

    billing_record = get_object_or_404(
        _all_billing_qs(), invoice_number=invoice_number
    )
    return render(request, 'accounting/billing-detail.html', {
        'billing_record': billing_record,
    })


# ─── ADMIN INVOICE PDF DOWNLOAD ────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def admin_download_invoice_pdf(request, invoice_number):
    deny = _require_admin(request)
    if deny:
        return deny

    billing_record = get_object_or_404(
        _all_billing_qs(), invoice_number=invoice_number
    )
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    _draw_invoice_pdf(pdf, billing_record)
    pdf.showPage()
    pdf.save()
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{billing_record.download_filename}"'
    return response


# ─── CHART DATA API (JSON) ─────────────────────────────────────

@login_required(login_url='/auth/admin/login/')
def chart_data_api(request):
    deny = _require_admin(request)
    if deny:
        return JsonResponse({'error': 'Access denied'}, status=403)

    if not accounting_tables_ready():
        return JsonResponse({'error': 'Tables not ready'}, status=503)

    today = timezone.localdate()
    all_records = BillingRecord.objects.all()

    # Monthly revenue (last 12 months)
    from datetime import timedelta
    twelve_months_ago = today.replace(day=1) - timedelta(days=365)
    monthly_data = (
        all_records.filter(payment_status='paid', date__gte=twelve_months_ago)
        .extra(select={'month': "strftime('%%Y-%%m', date)"})
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )

    # Source breakdown
    source_revenue = dict(
        all_records.filter(payment_status='paid')
        .values_list('source_type')
        .annotate(t=Sum('total_amount'))
        .values_list('source_type', 't')
    )

    # Status breakdown
    status_counts = dict(
        all_records.values_list('payment_status')
        .annotate(c=Count('id'))
        .values_list('payment_status', 'c')
    )

    return JsonResponse({
        'monthly_labels': [m['month'] for m in monthly_data],
        'monthly_values': [float(m['total']) for m in monthly_data],
        'source_labels': ['Appointments', 'Laboratory', 'Pharmacy'],
        'source_values': [
            float(source_revenue.get('appointment', 0)),
            float(source_revenue.get('laboratory', 0)),
            float(source_revenue.get('pharmacy', 0)),
        ],
        'status_labels': ['Paid', 'Pending', 'Cancelled'],
        'status_values': [
            status_counts.get('paid', 0),
            status_counts.get('pending', 0),
            status_counts.get('cancelled', 0),
        ],
    })
