import json
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import FieldDoesNotExist
from django.http import Http404
from django.db import models
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from Accounting.models import BillingRecord
from Accounting.utils import accounting_tables_ready
from Admins.forms import build_admin_form_class
from Admins.registry import get_admin_model_config, get_management_sections
from Doctors.models import Blog, Doctor
from Laboratory.models import LabBooking, LabReport, LabTest, TestCategory, TestPackage
from MainApps.models import Ambulance, Bed, BedAllotment, ContactMessage, Nurse, StaffMember, Ward
from Patients.models import Appointment, Patient
from Pharmacy.models import Order, Product


BADGE_CLASS_MAP = {
    "active": "bg-success-subtle text-success",
    "available": "bg-success-subtle text-success",
    "approved": "bg-success-subtle text-success",
    "completed": "bg-success-subtle text-success",
    "paid": "bg-success-subtle text-success",
    "true": "bg-success-subtle text-success",
    "yes": "bg-success-subtle text-success",
    "included": "bg-success-subtle text-success",
    "pending": "bg-warning-subtle text-warning",
    "processing": "bg-info-subtle text-info",
    "upcoming": "bg-info-subtle text-info",
    "confirmed": "bg-info-subtle text-info",
    "opd": "bg-primary-subtle text-primary",
    "ipd / ward": "bg-info-subtle text-info",
    "maintenance": "bg-warning-subtle text-warning",
    "on mission": "bg-primary-subtle text-primary",
    "on duty": "bg-success-subtle text-success",
    "on leave": "bg-warning-subtle text-warning",
    "inactive": "bg-secondary-subtle text-secondary",
    "off duty": "bg-secondary-subtle text-secondary",
    "false": "bg-secondary-subtle text-secondary",
    "no": "bg-secondary-subtle text-secondary",
    "cancelled": "bg-danger-subtle text-danger",
    "rejected": "bg-danger-subtle text-danger",
}


def _require_admin_user(request):
    profile = getattr(request.user, "profile", None)
    if not profile or profile.role != "admin":
        messages.error(request, "Access denied. Admin account required.")
        return None, redirect("/")
    return profile, None


def _safe_reverse(route_name):
    try:
        return reverse(route_name)
    except Exception:
        return ""


def _can_create(config):
    return not config.singleton or not config.model.objects.exists()


def _management_item_payload(config, active_slug="dashboard"):
    total_count = config.model.objects.count()
    return {
        "slug": config.slug,
        "title": config.plural_title,
        "description": config.description,
        "icon": config.icon,
        "count": total_count,
        "is_active": active_slug == config.slug,
        "list_url": reverse("Admins:management-list", kwargs={"slug": config.slug}),
        "add_url": reverse("Admins:management-create", kwargs={"slug": config.slug}),
        "can_create": _can_create(config),
        "singleton": config.singleton,
        "action_label": f"Add {config.title}",
    }


def _build_management_navigation(active_slug="dashboard"):
    sections = []
    for section_title, configs in get_management_sections().items():
        items = []
        for config in configs:
            items.append(_management_item_payload(config, active_slug=active_slug))
        sections.append({"title": section_title, "items": items})
    return sections


def _build_focus_management_cards(*slugs):
    cards = []
    for slug in slugs:
        config = get_admin_model_config(slug)
        if config:
            cards.append(_management_item_payload(config))
    return cards


def _build_filtered_management_url(slug, **filters):
    base_url = reverse("Admins:management-list", kwargs={"slug": slug})
    params = {key: value for key, value in filters.items() if value not in (None, "")}
    if not params:
        return base_url
    return f"{base_url}?{urlencode(params)}"


def _build_dashboard_management_card(slug, accent, metric, metric_label, highlights):
    config = get_admin_model_config(slug)
    if not config:
        return None
    payload = _management_item_payload(config)
    payload.update(
        {
            "accent": accent,
            "metric": metric,
            "metric_label": metric_label,
            "highlights": highlights,
        }
    )
    return payload


def _percentage(part, whole):
    if not whole:
        return 0
    return round((part / whole) * 100)


def _base_admin_context(active_slug="dashboard"):
    return {
        "active_model_slug": active_slug,
        "management_sections": _build_management_navigation(active_slug=active_slug),
        "related_tools": [
            {
                "title": "Accounting Dashboard",
                "description": "Invoices, billing records, and revenue tools.",
                "icon": "fa-solid fa-file-invoice-dollar",
                "url": _safe_reverse("Accounting:accounting-dashboard"),
            },
            {
                "title": "Doctor Directory",
                "description": "Review the live public doctor listing and discovery flow.",
                "icon": "fa-solid fa-user-doctor",
                "url": _safe_reverse("MainApps:doctor_list"),
            },
            {
                "title": "Laboratory Services",
                "description": "Open the public laboratory pages tied to booking flow.",
                "icon": "fa-solid fa-vials",
                "url": _safe_reverse("Laboratory:lab-home"),
            },
        ],
    }


def _get_config_or_404(slug):
    config = get_admin_model_config(slug)
    if not config:
        raise Http404("Unknown management section.")
    return config


def _apply_search(queryset, config, search_query):
    if not search_query or not config.search_fields:
        return queryset

    query = Q()
    for field_name in config.search_fields:
        query |= Q(**{f"{field_name}__icontains": search_query})
    return queryset.filter(query)


def _field_label(model, field_name):
    try:
        return model._meta.get_field(field_name).verbose_name.title()
    except FieldDoesNotExist:
        return field_name.replace("_", " ").title()


def _parse_filter_value(field, raw_value):
    if raw_value in (None, ""):
        return None

    if isinstance(field, models.BooleanField):
        normalized = str(raw_value).strip().lower()
        return normalized in {"1", "true", "yes", "active", "available"}

    if field.is_relation and not field.many_to_many:
        return str(raw_value).strip()

    return str(raw_value).strip()


def _apply_filters(queryset, config, active_filters):
    if not config.list_filters:
        return queryset

    filtered_queryset = queryset
    for field_name in config.list_filters:
        raw_value = active_filters.get(field_name, "")
        if raw_value in (None, ""):
            continue

        try:
            field = config.model._meta.get_field(field_name)
        except FieldDoesNotExist:
            continue

        parsed_value = _parse_filter_value(field, raw_value)
        if parsed_value is None:
            continue

        lookup = f"{field_name}_id" if field.is_relation and not field.many_to_many else field_name
        filtered_queryset = filtered_queryset.filter(**{lookup: parsed_value})

    return filtered_queryset


def _build_filter_options(queryset, config, field_name):
    try:
        field = config.model._meta.get_field(field_name)
    except FieldDoesNotExist:
        return []

    if getattr(field, "choices", None):
        return [{"value": str(value), "label": str(label)} for value, label in field.choices]

    if isinstance(field, models.BooleanField):
        return [
            {"value": "true", "label": "Yes"},
            {"value": "false", "label": "No"},
        ]

    if field.is_relation and not field.many_to_many:
        related_ids = list(
            queryset.exclude(**{f"{field_name}__isnull": True})
            .order_by()
            .values_list(f"{field_name}_id", flat=True)
            .distinct()
        )
        if not related_ids:
            return []

        options = []
        for obj in field.related_model.objects.filter(pk__in=related_ids).order_by("pk"):
            options.append({"value": str(obj.pk), "label": str(obj)})
        return options

    distinct_values = (
        queryset.exclude(**{f"{field_name}__isnull": True})
        .exclude(**{field_name: ""})
        .order_by()
        .values_list(field_name, flat=True)
        .distinct()
    )
    distinct_values = sorted(str(value) for value in distinct_values)
    return [{"value": value, "label": value} for value in distinct_values]


def _build_filter_definitions(queryset, config, active_filters):
    filters = []
    for field_name in config.list_filters:
        options = _build_filter_options(queryset, config, field_name)
        if not options:
            continue
        filters.append(
            {
                "name": field_name,
                "label": _field_label(config.model, field_name),
                "value": active_filters.get(field_name, ""),
                "options": options,
            }
        )
    return filters


def _normalize_cell(raw_value, field=None):
    url = ""
    badge_class = ""

    if raw_value in (None, ""):
        return {"display": "-", "badge_class": "", "url": "", "title": ""}

    if field and getattr(field, "choices", None):
        display = str(raw_value)
        badge_class = BADGE_CLASS_MAP.get(display.lower(), "")
        return {"display": display, "badge_class": badge_class, "url": "", "title": display}

    if isinstance(raw_value, bool):
        display = "Yes" if raw_value else "No"
        badge_class = BADGE_CLASS_MAP["yes" if raw_value else "no"]
        return {"display": display, "badge_class": badge_class, "url": "", "title": display}

    if isinstance(field, models.DateTimeField):
        display = timezone.localtime(raw_value).strftime("%d %b %Y, %I:%M %p") if timezone.is_aware(raw_value) else raw_value.strftime("%d %b %Y, %I:%M %p")
        return {"display": display, "badge_class": "", "url": "", "title": display}

    if isinstance(field, models.DateField):
        display = raw_value.strftime("%d %b %Y")
        return {"display": display, "badge_class": "", "url": "", "title": display}

    if isinstance(field, models.FileField):
        display = getattr(raw_value, "name", "").split("/")[-1] or "Uploaded file"
        url = raw_value.url if getattr(raw_value, "url", "") else ""
        return {"display": display, "badge_class": "", "url": url, "title": display}

    display = str(raw_value)
    badge_class = BADGE_CLASS_MAP.get(display.lower(), "")
    return {"display": display, "badge_class": badge_class, "url": url, "title": display}


def _serialize_field_value(obj, field_name):
    raw_value = None
    field = None

    try:
        field = obj._meta.get_field(field_name)
    except FieldDoesNotExist:
        field = None

    display_method = getattr(obj, f"get_{field_name}_display", None)
    if callable(display_method):
        raw_value = display_method()
    else:
        raw_value = getattr(obj, field_name, None)
        if callable(raw_value):
            raw_value = raw_value()

    if isinstance(raw_value, models.Model):
        return {
            "display": str(raw_value),
            "badge_class": "",
            "url": "",
            "title": str(raw_value),
        }

    return _normalize_cell(raw_value, field=field)


def _build_table_rows(queryset, config):
    labels = [_field_label(config.model, field_name) for field_name in config.list_display]
    rows = []
    for obj in queryset:
        cells = []
        for index, field_name in enumerate(config.list_display):
            cell = _serialize_field_value(obj, field_name)
            cell["label"] = labels[index]
            cells.append(cell)
        rows.append(
            {
                "object": obj,
                "pk": obj.pk,
                "title": str(obj),
                "cells": cells,
            }
        )
    return rows


@login_required(login_url="/auth/admin/login/")
def admin_dashboard(request):
    _, redirect_response = _require_admin_user(request)
    if redirect_response:
        return redirect_response

    today = timezone.localdate()
    patients = Patient.objects.select_related("user", "user__profile")
    doctors = Doctor.objects.select_related("user", "user__profile").prefetch_related("specialities")
    nurses = Nurse.objects.select_related("hospital", "assigned_ward")
    staff_members = StaffMember.objects.select_related("hospital", "assigned_ward")
    appointments = Appointment.objects.select_related(
        "doctor", "doctor__user", "patient", "patient__user", "patient__user__profile", "time_slot"
    )

    recent_patients = patients.order_by("-created_at")[:6]
    recent_doctors = doctors.annotate(appointment_volume=Count("patient_appointments")).order_by("-created_at")[:6]
    recent_nurses = nurses.order_by("-created_at")[:6]
    recent_staff_members = staff_members.order_by("-created_at")[:6]
    recent_appointments = appointments.order_by("-created_at")[:6]
    current_admissions = BedAllotment.objects.select_related("bed", "bed__ward").filter(is_active=True).order_by("-allotment_date")[:6]
    recent_lab_bookings = LabBooking.objects.select_related(
        "patient", "patient__user", "package", "user"
    ).prefetch_related("tests").order_by("-created_at")[:6]
    recent_contact_messages = ContactMessage.objects.order_by("-created_at")[:5]
    billing_ready = accounting_tables_ready()

    total_revenue = Decimal("0.00")
    today_revenue = Decimal("0.00")
    pending_amount = Decimal("0.00")
    monthly_labels = []
    monthly_values = []
    source_revenue = {"appointment": 0, "laboratory": 0, "pharmacy": 0}
    status_counts = {"paid": 0, "pending": 0, "cancelled": 0}
    recent_invoices = []

    if billing_ready:
        all_records = BillingRecord.objects.all()
        total_revenue = all_records.filter(payment_status="paid").aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
        today_revenue = all_records.filter(payment_status="paid", date=today).aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
        pending_amount = all_records.filter(payment_status="pending").aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")

        twelve_months_ago = today.replace(day=1) - timedelta(days=365)
        monthly_data = (
            all_records.filter(payment_status="paid", date__gte=twelve_months_ago)
            .extra(select={"month": "strftime('%%Y-%%m', date)"})
            .values("month")
            .annotate(total=Sum("total_amount"))
            .order_by("month")
        )
        monthly_labels = [row["month"] for row in monthly_data]
        monthly_values = [float(row["total"]) for row in monthly_data]

        for row in all_records.filter(payment_status="paid").values("source_type").annotate(total=Sum("total_amount")):
            source_revenue[row["source_type"]] = float(row["total"])

        for row in all_records.values("payment_status").annotate(total=Count("id")):
            status_counts[row["payment_status"]] = row["total"]

        recent_invoices = all_records.select_related("patient", "patient__user").order_by("-created_at")[:5]

    active_doctors_count = doctors.filter(is_active=True).count()
    active_patients_count = patients.filter(is_active=True).count()
    nurse_count = nurses.count()
    nurses_on_duty_count = nurses.filter(is_active=True, status="on_duty").count()
    active_staff_count = staff_members.filter(is_active=True, status="active").count()
    appointments_count = appointments.count()
    today_appointments_count = appointments.filter(appointment_date__date=today).count()
    opd_ticket_count = appointments.filter(patient_type="opd").count()
    emergency_ticket_count = appointments.filter(patient_type="emergency").count()
    ipd_ticket_count = appointments.filter(patient_type="ipd").count()
    pending_appointments_count = appointments.filter(status="pending").count()
    upcoming_appointments_count = appointments.filter(status="upcoming").count()
    completed_appointments_count = appointments.filter(status="completed").count()
    total_beds_count = Bed.objects.count()
    occupied_beds_count = Bed.objects.filter(is_occupied=True).count()
    available_beds_count = max(total_beds_count - occupied_beds_count, 0)
    occupancy_rate = _percentage(occupied_beds_count, total_beds_count)
    active_admissions_count = BedAllotment.objects.filter(is_active=True).count()
    ambulance_on_mission_count = Ambulance.objects.filter(status="On Mission").count()
    ambulance_available_count = Ambulance.objects.filter(status="Available").count()
    doctor_available_count = doctors.filter(is_active=True, availability="available").count()
    unread_messages_count = ContactMessage.objects.filter(is_read=False).count()
    today_lab_bookings_count = LabBooking.objects.filter(created_at__date=today).count()

    stats_cards = [
        {"label": "Registered Patients", "value": patients.count(), "icon": "fa-solid fa-user-injured", "accent": "success"},
        {"label": "Active Doctors", "value": active_doctors_count, "icon": "fa-solid fa-user-doctor", "accent": "primary"},
        {"label": "Nurses On Duty", "value": nurses_on_duty_count, "icon": "fa-solid fa-user-nurse", "accent": "info"},
        {"label": "Active Staff", "value": active_staff_count, "icon": "fa-solid fa-users-gear", "accent": "secondary"},
        {"label": "Today's Doctor Tickets", "value": today_appointments_count, "icon": "fa-solid fa-ticket", "accent": "warning"},
        {"label": "OPD Tickets", "value": opd_ticket_count, "icon": "fa-solid fa-stethoscope", "accent": "primary"},
        {"label": "Emergency Tickets", "value": emergency_ticket_count, "icon": "fa-solid fa-truck-medical", "accent": "danger"},
        {"label": "Occupied Beds", "value": occupied_beds_count, "icon": "fa-solid fa-bed", "accent": "info"},
    ]

    hospital_summary_cards = [
        {"label": "Pending Doctor Queue", "value": pending_appointments_count, "meta": "Awaiting response"},
        {"label": "Upcoming Visits", "value": upcoming_appointments_count, "meta": "Scheduled next"},
        {"label": "Completed Visits", "value": completed_appointments_count, "meta": "Closed successfully"},
        {"label": "IPD / Ward Tickets", "value": ipd_ticket_count, "meta": "Admission-linked visits"},
        {"label": "Active Admissions", "value": active_admissions_count, "meta": "Currently occupying beds"},
        {"label": "Bed Occupancy", "value": f"{occupancy_rate}%", "meta": f"{occupied_beds_count}/{total_beds_count or 0} beds occupied"},
        {"label": "Ambulances On Mission", "value": ambulance_on_mission_count, "meta": "Emergency movement"},
        {"label": "Ambulances Available", "value": ambulance_available_count, "meta": "Ready for dispatch"},
    ]

    workforce_cards = [
        {"label": "Doctors Available Now", "value": doctor_available_count, "meta": "Ready for consultation"},
        {"label": "Total Nurses", "value": nurse_count, "meta": "Across wards and shifts"},
        {"label": "Unread Messages", "value": unread_messages_count, "meta": "Contact and inquiry desk"},
        {"label": "Today Lab Bookings", "value": today_lab_bookings_count, "meta": "Booked diagnostics"},
    ]

    visit_mix_cards = [
        {"label": "OPD Flow", "value": opd_ticket_count, "subtext": "Outpatient consultations"},
        {"label": "Emergency Flow", "value": emergency_ticket_count, "subtext": "Emergency department tickets"},
        {"label": "IPD / Ward Flow", "value": ipd_ticket_count, "subtext": "Inpatient and ward visits"},
        {"label": "Available Beds", "value": available_beds_count, "subtext": "Beds ready for new admissions"},
    ]

    operational_cards = [
        {"label": "Today's Appointments", "value": today_appointments_count},
        {"label": "Today's Lab Bookings", "value": today_lab_bookings_count},
        {"label": "Lab Categories", "value": TestCategory.objects.count()},
        {"label": "Lab Packages", "value": TestPackage.objects.filter(is_active=True).count()},
        {"label": "Pharmacy Orders", "value": Order.objects.count()},
        {"label": "Active Blogs", "value": Blog.objects.filter(status="active").count()},
    ]

    finance_cards = [
        {"label": "Total Revenue", "value": total_revenue},
        {"label": "Today Revenue", "value": today_revenue},
        {"label": "Pending Amount", "value": pending_amount},
        {"label": "Billing Records", "value": BillingRecord.objects.count() if billing_ready else 0},
    ]

    hospital_directory_cards = [
        _build_dashboard_management_card(
            "patients",
            "success",
            active_patients_count,
            "Active patient records",
            [
                {"label": "Total", "value": patients.count()},
                {"label": "Inactive", "value": max(patients.count() - active_patients_count, 0)},
                {"label": "Manage", "value": "Profiles"},
            ],
        ),
        _build_dashboard_management_card(
            "doctors",
            "primary",
            doctor_available_count,
            "Doctors available now",
            [
                {"label": "Active", "value": active_doctors_count},
                {"label": "Accepting New", "value": doctors.filter(accepting_new_patients=True).count()},
                {"label": "Manage", "value": "Roster"},
            ],
        ),
        _build_dashboard_management_card(
            "appointments",
            "warning",
            today_appointments_count,
            "Today's doctor tickets",
            [
                {"label": "Pending", "value": pending_appointments_count},
                {"label": "OPD", "value": opd_ticket_count},
                {"label": "Emergency", "value": emergency_ticket_count},
            ],
        ),
        _build_dashboard_management_card(
            "nurses",
            "info",
            nurses_on_duty_count,
            "Nurses on active duty",
            [
                {"label": "Total", "value": nurse_count},
                {"label": "Night Shift", "value": nurses.filter(shift="night").count()},
                {"label": "Wards", "value": Ward.objects.count()},
            ],
        ),
        _build_dashboard_management_card(
            "staff-members",
            "secondary",
            active_staff_count,
            "Active support staff",
            [
                {"label": "Total", "value": staff_members.count()},
                {"label": "Front Desk", "value": staff_members.filter(department__iexact="Front Desk").count()},
                {"label": "Billing", "value": staff_members.filter(department__iexact="Billing").count()},
            ],
        ),
        _build_dashboard_management_card(
            "beds",
            "danger",
            available_beds_count,
            "Beds ready for admission",
            [
                {"label": "Occupied", "value": occupied_beds_count},
                {"label": "Admissions", "value": active_admissions_count},
                {"label": "Occupancy", "value": f"{occupancy_rate}%"},
            ],
        ),
    ]
    hospital_directory_cards = [card for card in hospital_directory_cards if card]

    ticket_lane_cards = [
        {
            "title": "OPD Queue",
            "value": opd_ticket_count,
            "description": "Outpatient consultation tickets waiting across departments.",
            "icon": "fa-solid fa-stethoscope",
            "accent": "primary",
            "list_url": _build_filtered_management_url("appointments", patient_type="opd"),
            "secondary_url": _build_filtered_management_url("appointments", patient_type="opd", status="pending"),
            "secondary_label": "Pending OPD",
        },
        {
            "title": "Emergency Queue",
            "value": emergency_ticket_count,
            "description": "Emergency department visits and urgent doctor tickets.",
            "icon": "fa-solid fa-truck-medical",
            "accent": "danger",
            "list_url": _build_filtered_management_url("appointments", patient_type="emergency"),
            "secondary_url": _build_filtered_management_url("appointments", patient_type="emergency", status="pending"),
            "secondary_label": "Pending Emergency",
        },
        {
            "title": "Doctor Follow-up",
            "value": upcoming_appointments_count,
            "description": "Upcoming doctor appointments already scheduled for follow-up.",
            "icon": "fa-solid fa-calendar-days",
            "accent": "info",
            "list_url": _build_filtered_management_url("appointments", status="upcoming"),
            "secondary_url": reverse("Admins:management-create", kwargs={"slug": "appointments"}),
            "secondary_label": "Create Ticket",
        },
    ]

    context = {
        **_base_admin_context(active_slug="dashboard"),
        "page_title": "Hospital Admin Dashboard",
        "page_description": "Monitor patients, doctors, nurses, staff, appointments, admissions, diagnostics, and billing from one responsive control room.",
        "active_doctors_count": active_doctors_count,
        "active_patients_count": active_patients_count,
        "nurse_count": nurse_count,
        "nurses_on_duty_count": nurses_on_duty_count,
        "active_staff_count": active_staff_count,
        "appointments_count": appointments_count,
        "today_appointments_count": today_appointments_count,
        "opd_ticket_count": opd_ticket_count,
        "emergency_ticket_count": emergency_ticket_count,
        "ipd_ticket_count": ipd_ticket_count,
        "occupied_beds_count": occupied_beds_count,
        "available_beds_count": available_beds_count,
        "occupancy_rate": occupancy_rate,
        "active_admissions_count": active_admissions_count,
        "ambulance_on_mission_count": ambulance_on_mission_count,
        "ambulance_available_count": ambulance_available_count,
        "lab_bookings_count": LabBooking.objects.count(),
        "lab_tests_count": LabTest.objects.count(),
        "lab_reports_count": LabReport.objects.count(),
        "pharmacy_products_count": Product.objects.filter(is_active=True).count(),
        "pharmacy_orders_count": Order.objects.count(),
        "active_blogs_count": Blog.objects.filter(status="active").count(),
        "billing_records_count": BillingRecord.objects.count() if billing_ready else 0,
        "stats_cards": stats_cards,
        "hospital_summary_cards": hospital_summary_cards,
        "workforce_cards": workforce_cards,
        "visit_mix_cards": visit_mix_cards,
        "operational_cards": operational_cards,
        "finance_cards": finance_cards,
        "ticket_lane_cards": ticket_lane_cards,
        "hospital_directory_cards": hospital_directory_cards,
        "billing_ready": billing_ready,
        "management_focus_cards": _build_focus_management_cards(
            "patients",
            "doctors",
            "nurses",
            "staff-members",
            "appointments",
            "wards",
            "beds",
        ),
        "recent_patients": recent_patients,
        "recent_doctors": recent_doctors,
        "recent_nurses": recent_nurses,
        "recent_staff_members": recent_staff_members,
        "recent_appointments": recent_appointments,
        "current_admissions": current_admissions,
        "recent_lab_bookings": recent_lab_bookings,
        "recent_contact_messages": recent_contact_messages,
        "recent_invoices": recent_invoices,
        "appointment_revenue": source_revenue.get("appointment", 0),
        "laboratory_revenue": source_revenue.get("laboratory", 0),
        "pharmacy_revenue": source_revenue.get("pharmacy", 0),
        "paid_count": status_counts.get("paid", 0),
        "pending_invoice_count": status_counts.get("pending", 0),
        "cancelled_invoice_count": status_counts.get("cancelled", 0),
        "appt_pending": pending_appointments_count,
        "appt_upcoming": upcoming_appointments_count,
        "appt_completed": completed_appointments_count,
        "appt_cancelled": appointments.filter(status="cancelled").count(),
        "lab_pending": LabBooking.objects.filter(status="pending").count(),
        "lab_confirmed": LabBooking.objects.filter(status="confirmed").count(),
        "lab_processing": LabBooking.objects.filter(status="processing").count(),
        "lab_completed": LabBooking.objects.filter(status="completed").count(),
        "lab_cancelled": LabBooking.objects.filter(status="cancelled").count(),
        "monthly_labels_json": json.dumps(monthly_labels),
        "monthly_values_json": json.dumps(monthly_values),
    }
    return render(request, "admins/admin-dashboard.html", context)


@login_required(login_url="/auth/admin/login/")
def management_list(request, slug):
    _, redirect_response = _require_admin_user(request)
    if redirect_response:
        return redirect_response

    config = _get_config_or_404(slug)
    queryset = config.model.objects.all()
    if config.ordering:
        queryset = queryset.order_by(*config.ordering)

    available_queryset = queryset
    active_filters = {
        field_name: request.GET.get(field_name, "").strip()
        for field_name in config.list_filters
    }
    search_query = request.GET.get("q", "").strip()
    queryset = _apply_filters(queryset, config, active_filters)
    queryset = _apply_search(queryset, config, search_query)
    total_count = queryset.count()
    filters = _build_filter_definitions(available_queryset, config, active_filters)
    active_filter_count = sum(1 for value in active_filters.values() if value)

    context = {
        **_base_admin_context(active_slug=slug),
        "config": config,
        "page_title": config.plural_title,
        "page_description": config.description,
        "headers": [_field_label(config.model, field_name) for field_name in config.list_display],
        "rows": _build_table_rows(queryset, config),
        "search_query": search_query,
        "total_count": total_count,
        "available_total_count": available_queryset.count(),
        "filters": filters,
        "active_filters": active_filters,
        "active_filter_count": active_filter_count,
        "can_create": _can_create(config),
    }
    return render(request, "admins/admin-model-list.html", context)


@login_required(login_url="/auth/admin/login/")
def management_create(request, slug):
    _, redirect_response = _require_admin_user(request)
    if redirect_response:
        return redirect_response

    config = _get_config_or_404(slug)

    if config.singleton and config.model.objects.exists():
        existing = config.model.objects.first()
        messages.info(request, f"{config.title} already exists. You can update the existing record instead.")
        return redirect("Admins:management-edit", slug=slug, pk=existing.pk)

    form_class = build_admin_form_class(config)
    if request.method == "POST":
        form = form_class(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save()
            messages.success(request, f"{config.title} created successfully.")
            return redirect("Admins:management-edit", slug=slug, pk=obj.pk)
        messages.error(request, "Please correct the errors below.")
    else:
        form = form_class()

    context = {
        **_base_admin_context(active_slug=slug),
        "config": config,
        "page_title": f"Add {config.title}",
        "page_description": config.description,
        "form": form,
        "form_mode": "create",
        "object_label": config.title,
        "list_url": reverse("Admins:management-list", kwargs={"slug": slug}),
    }
    return render(request, "admins/admin-model-form.html", context)


@login_required(login_url="/auth/admin/login/")
def management_edit(request, slug, pk):
    _, redirect_response = _require_admin_user(request)
    if redirect_response:
        return redirect_response

    config = _get_config_or_404(slug)
    obj = get_object_or_404(config.model, pk=pk)
    form_class = build_admin_form_class(config)

    if request.method == "POST":
        form = form_class(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, f"{config.title} updated successfully.")
            return redirect("Admins:management-edit", slug=slug, pk=obj.pk)
        messages.error(request, "Please correct the errors below.")
    else:
        form = form_class(instance=obj)

    context = {
        **_base_admin_context(active_slug=slug),
        "config": config,
        "page_title": f"Edit {config.title}",
        "page_description": config.description,
        "form": form,
        "form_mode": "edit",
        "object": obj,
        "object_label": str(obj),
        "list_url": reverse("Admins:management-list", kwargs={"slug": slug}),
    }
    return render(request, "admins/admin-model-form.html", context)


@login_required(login_url="/auth/admin/login/")
def management_delete(request, slug, pk):
    _, redirect_response = _require_admin_user(request)
    if redirect_response:
        return redirect_response

    config = _get_config_or_404(slug)
    obj = get_object_or_404(config.model, pk=pk)

    if request.method == "POST":
        if not config.allow_delete:
            messages.warning(request, f"{config.title} cannot be deleted from this dashboard.")
        else:
            object_label = str(obj)
            obj.delete()
            messages.success(request, f"{config.title} \"{object_label}\" deleted successfully.")
        return redirect("Admins:management-list", slug=slug)

    return redirect("Admins:management-list", slug=slug)
