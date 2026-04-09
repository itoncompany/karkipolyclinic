import random
import string
from decimal import Decimal

from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone


class BillingRecord(models.Model):
    SOURCE_CHOICES = [
        ('patient_ticket', 'Patient Ticket'),
        ('appointment', 'Doctor Appointment'),
        ('laboratory', 'Laboratory'),
        ('pharmacy', 'Pharmacy'),
        ('inpatient', 'Inpatient / Admission'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ]

    patient = models.ForeignKey(
        'Patients.Patient',
        on_delete=models.CASCADE,
        related_name='billing_records',
    )
    doctor = models.ForeignKey(
        'Doctors.Doctor',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_records',
    )
    appointment = models.OneToOneField(
        'Patients.Appointment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_record',
    )
    lab_booking = models.OneToOneField(
        'Laboratory.LabBooking',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_record',
    )
    pharmacy_order = models.OneToOneField(
        'Pharmacy.Order',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_record',
    )
    invoice_number = models.CharField(max_length=24, unique=True, editable=False)
    patient_number = models.CharField(max_length=30, blank=True)
    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    reference_number = models.CharField(max_length=50, blank=True)
    title = models.CharField(max_length=300)
    provider_name = models.CharField(max_length=300, blank=True)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    date = models.DateField(default=timezone.localdate)
    service_date = models.DateField(null=True, blank=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.invoice_number} - {self.patient.display_name}'

    def clean(self):
        super().clean()

        self.subtotal = Decimal(self.subtotal or 0)
        self.tax_amount = Decimal(self.tax_amount or 0)
        self.discount_amount = Decimal(self.discount_amount or 0)

        for field_name, value in (
            ('subtotal', self.subtotal),
            ('tax_amount', self.tax_amount),
            ('discount_amount', self.discount_amount),
        ):
            if value < 0:
                raise ValidationError({field_name: 'Amounts cannot be negative.'})

        linked_sources = {
            'appointment': self.appointment_id,
            'laboratory': self.lab_booking_id,
            'pharmacy': self.pharmacy_order_id,
        }
        active_links = [source for source, value in linked_sources.items() if value]

        if len(active_links) > 1:
            raise ValidationError('Only one linked source record can be attached to a billing record.')

        if self.source_type in {'patient_ticket', 'inpatient'} and active_links:
            raise ValidationError({'source_type': 'Manual patient ticket or inpatient billing cannot be linked to appointment, laboratory, or pharmacy records.'})

        if active_links and self.source_type != active_links[0]:
            raise ValidationError({'source_type': f'Source type must match the linked {active_links[0]} record.'})

        total_amount = self.subtotal + self.tax_amount - self.discount_amount
        if total_amount < 0:
            raise ValidationError({'discount_amount': 'Discount cannot make the total amount negative.'})

    def generate_invoice_number(self):
        today = timezone.localdate().strftime('%Y%m%d')
        suffix = ''.join(random.choices(string.digits, k=4))
        return f'INV-{today}-{suffix}'

    def calculate_total_amount(self):
        return Decimal(self.subtotal or 0) + Decimal(self.tax_amount or 0) - Decimal(self.discount_amount or 0)

    def recalculate_totals(self, save=True):
        subtotal = self.items.aggregate(total=models.Sum('line_total'))['total'] or Decimal('0.00')
        total_amount = subtotal + Decimal(self.tax_amount or 0) - Decimal(self.discount_amount or 0)
        self.subtotal = subtotal
        self.total_amount = total_amount

        if save and self.pk:
            BillingRecord.objects.filter(pk=self.pk).update(
                subtotal=subtotal,
                total_amount=total_amount,
                updated_at=timezone.now(),
            )
        return self

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            invoice_number = self.generate_invoice_number()
            while BillingRecord.objects.filter(invoice_number=invoice_number).exists():
                invoice_number = self.generate_invoice_number()
            self.invoice_number = invoice_number

        if self.patient_id and not self.patient_number:
            self.patient_number = self.patient.unique_identifier

        self.subtotal = Decimal(self.subtotal or 0)
        self.tax_amount = Decimal(self.tax_amount or 0)
        self.discount_amount = Decimal(self.discount_amount or 0)
        self.total_amount = self.calculate_total_amount()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def source_label(self):
        return self.get_source_type_display()

    @property
    def source_badge_class(self):
        return {
            'patient_ticket': 'bg-primary-subtle text-primary',
            'appointment': 'bg-info-subtle text-info',
            'laboratory': 'bg-warning-subtle text-warning',
            'pharmacy': 'bg-success-subtle text-success',
            'inpatient': 'bg-dark-subtle text-dark',
        }.get(self.source_type, 'bg-secondary-subtle text-secondary')

    @property
    def display_provider(self):
        if self.provider_name:
            return self.provider_name
        if self.doctor:
            return f'Dr. {self.doctor.full_name}'
        return self.get_source_type_display()

    @property
    def balance_amount(self):
        return self.total_amount if self.payment_status != 'paid' else Decimal('0.00')

    @property
    def download_filename(self):
        return f'{self.invoice_number}_{self.patient_number or "patient"}.pdf'


class BillingLineItem(models.Model):
    CATEGORY_CHOICES = [
        ('patient_ticket', 'Patient Ticket'),
        ('consultation', 'Consultation'),
        ('laboratory', 'Laboratory'),
        ('pharmacy', 'Pharmacy'),
        ('room_charge', 'Room Charge'),
        ('equipment', 'Equipment'),
        ('nursing', 'Nursing Care'),
        ('service', 'Service Charge'),
        ('other', 'Other'),
    ]

    billing_record = models.ForeignKey(
        BillingRecord,
        on_delete=models.CASCADE,
        related_name='items',
    )
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
    description = models.CharField(max_length=300)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.billing_record.invoice_number} - {self.description}'

    def clean(self):
        super().clean()
        if self.quantity < 1:
            raise ValidationError({'quantity': 'Quantity must be at least 1.'})
        if Decimal(self.unit_price or 0) < 0:
            raise ValidationError({'unit_price': 'Unit price cannot be negative.'})

    def _refresh_parent_totals(self, previous_billing_record_id=None):
        if previous_billing_record_id and previous_billing_record_id != self.billing_record_id:
            previous_record = BillingRecord.objects.filter(pk=previous_billing_record_id).first()
            if previous_record:
                previous_record.recalculate_totals()

        if self.billing_record_id:
            self.billing_record.recalculate_totals()

    def save(self, *args, **kwargs):
        previous_billing_record_id = None
        if self.pk:
            previous_billing_record_id = (
                BillingLineItem.objects.filter(pk=self.pk)
                .values_list('billing_record_id', flat=True)
                .first()
            )
        self.unit_price = Decimal(self.unit_price or 0)
        self.line_total = self.unit_price * self.quantity
        self.full_clean()
        super().save(*args, **kwargs)
        self._refresh_parent_totals(previous_billing_record_id=previous_billing_record_id)

    def delete(self, *args, **kwargs):
        billing_record_id = self.billing_record_id
        super().delete(*args, **kwargs)
        billing_record = BillingRecord.objects.filter(pk=billing_record_id).first()
        if billing_record:
            billing_record.recalculate_totals()
