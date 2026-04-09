from decimal import Decimal

from django.db import transaction

from Accounting.models import BillingLineItem, BillingRecord
from Accounting.utils import accounting_tables_ready
from Patients.models import Patient


ZERO = Decimal('0.00')


def _to_decimal(value):
    return Decimal(str(value or ZERO))


def _ensure_patient(user):
    patient = getattr(user, 'patient_profile', None)
    if patient is None:
        patient, _ = Patient.objects.get_or_create(user=user)
    return patient


def _replace_line_items(billing_record, items):
    billing_record.items.all().delete()

    subtotal = ZERO
    line_items = []
    for item in items:
        quantity = int(item.get('quantity', 1) or 1)
        unit_price = _to_decimal(item.get('unit_price'))
        line_total = unit_price * quantity
        subtotal += line_total
        line_items.append(
            BillingLineItem(
                billing_record=billing_record,
                category=item.get('category', 'other'),
                description=item.get('description', ''),
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    BillingLineItem.objects.bulk_create(line_items)
    billing_record.subtotal = subtotal
    billing_record.total_amount = subtotal + billing_record.tax_amount - billing_record.discount_amount
    billing_record.save(update_fields=['subtotal', 'total_amount', 'updated_at'])
    return billing_record


@transaction.atomic
def sync_appointment_billing(appointment):
    if not accounting_tables_ready():
        return None

    patient = appointment.patient
    doctor = appointment.doctor
    consultation_fee = _to_decimal(getattr(doctor, 'consultation_fee', ZERO))

    billing_record, _ = BillingRecord.objects.get_or_create(
        appointment=appointment,
        defaults={
            'patient': patient,
            'doctor': doctor,
            'source_type': 'appointment',
            'title': f'Appointment with Dr. {doctor.full_name}',
        },
    )

    billing_record.patient = patient
    billing_record.patient_number = patient.unique_identifier
    billing_record.doctor = doctor
    billing_record.source_type = 'appointment'
    billing_record.reference_number = f'APT-{appointment.id}'
    billing_record.title = f'Appointment with Dr. {doctor.full_name}'
    billing_record.provider_name = f'Dr. {doctor.full_name}'
    billing_record.payment_status = 'cancelled' if appointment.status == 'cancelled' else (
        'paid' if appointment.status == 'completed' else 'pending'
    )
    billing_record.service_date = appointment.appointment_date.date()
    billing_record.notes = appointment.reason
    billing_record.tax_amount = ZERO
    billing_record.discount_amount = ZERO
    billing_record.save()

    return _replace_line_items(
        billing_record,
        [
            {
                'category': 'consultation',
                'description': f'Doctor consultation with Dr. {doctor.full_name}',
                'quantity': 1,
                'unit_price': consultation_fee,
            }
        ],
    )


@transaction.atomic
def sync_lab_billing(lab_booking):
    if not accounting_tables_ready():
        return None

    patient = lab_booking.patient or _ensure_patient(lab_booking.user)
    items = []

    if lab_booking.package:
        items.append(
            {
                'category': 'laboratory',
                'description': f'Package: {lab_booking.package.name}',
                'quantity': 1,
                'unit_price': _to_decimal(lab_booking.package.price),
            }
        )

    for test in lab_booking.tests.all():
        items.append(
            {
                'category': 'laboratory',
                'description': f'Test: {test.name}',
                'quantity': 1,
                'unit_price': _to_decimal(test.price),
            }
        )

    billing_record, _ = BillingRecord.objects.get_or_create(
        lab_booking=lab_booking,
        defaults={
            'patient': patient,
            'source_type': 'laboratory',
            'title': f'Laboratory Booking {lab_booking.booking_id}',
        },
    )

    billing_record.patient = patient
    billing_record.patient_number = patient.unique_identifier
    billing_record.source_type = 'laboratory'
    billing_record.reference_number = lab_booking.booking_id
    billing_record.title = f'Laboratory Booking {lab_booking.booking_id}'
    billing_record.provider_name = 'Karki Laboratory'
    billing_record.payment_status = 'cancelled' if lab_booking.status == 'cancelled' else (
        'paid' if lab_booking.status == 'completed' else 'pending'
    )
    billing_record.service_date = lab_booking.preferred_date
    billing_record.notes = lab_booking.notes
    billing_record.tax_amount = ZERO
    billing_record.discount_amount = ZERO
    billing_record.save()

    if not items:
        items = [
            {
                'category': 'laboratory',
                'description': f'Laboratory services for booking {lab_booking.booking_id}',
                'quantity': 1,
                'unit_price': _to_decimal(lab_booking.total_amount),
            }
        ]

    return _replace_line_items(billing_record, items)


@transaction.atomic
def sync_pharmacy_billing(order):
    if not accounting_tables_ready():
        return None

    patient = _ensure_patient(order.user)
    stores = {
        item.product.pharmacy.name
        for item in order.items.select_related('product', 'product__pharmacy').all()
        if item.product and item.product.pharmacy
    }
    provider_name = ', '.join(sorted(stores)) or 'Karki Pharmacy'

    billing_record, _ = BillingRecord.objects.get_or_create(
        pharmacy_order=order,
        defaults={
            'patient': patient,
            'source_type': 'pharmacy',
            'title': f'Pharmacy Order #{order.pk}',
        },
    )

    billing_record.patient = patient
    billing_record.patient_number = patient.unique_identifier
    billing_record.source_type = 'pharmacy'
    billing_record.reference_number = f'ORD-{order.pk}'
    billing_record.title = f'Pharmacy Order #{order.pk}'
    billing_record.provider_name = provider_name
    billing_record.payment_status = 'cancelled' if order.status == 'cancelled' else (
        'paid' if order.status in ['processing', 'shipped', 'delivered'] else 'pending'
    )
    billing_record.service_date = order.created_at.date()
    billing_record.notes = order.order_notes
    billing_record.tax_amount = ZERO
    billing_record.discount_amount = ZERO
    billing_record.save()

    items = [
        {
            'category': 'pharmacy',
            'description': item.product_name,
            'quantity': item.quantity,
            'unit_price': _to_decimal(item.price),
        }
        for item in order.items.all()
    ]
    return _replace_line_items(billing_record, items)
