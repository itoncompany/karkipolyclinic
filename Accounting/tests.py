from datetime import time, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Accounting.models import BillingRecord
from Accounting.services import sync_appointment_billing
from Authentications.models import UserProfile
from Doctors.models import Doctor, TimeSlot
from Laboratory.models import LabCart, LabCartItem, LabTest, TestCategory
from Patients.models import Appointment, Patient
from Pharmacy.models import Cart, CartItem, Order, PharmacyStore, Product


class AccountingIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.patient_user = User.objects.create_user(username='acct-patient', password='testpass123')
        UserProfile.objects.create(user=cls.patient_user, role='patient')
        cls.patient = Patient.objects.create(user=cls.patient_user, address='Kathmandu')

        cls.doctor_user = User.objects.create_user(username='acct-doctor', password='testpass123')
        UserProfile.objects.create(user=cls.doctor_user, role='doctor')
        cls.doctor = Doctor.objects.create(
            user=cls.doctor_user,
            display_name='Sagar Doctor',
            consultation_fee='1200.00',
            is_active=True,
        )
        cls.slot = TimeSlot.objects.create(
            doctor=cls.doctor,
            day='monday',
            start_time=time(10, 0),
            end_time=time(10, 30),
            is_available=True,
        )

        cls.lab_category = TestCategory.objects.create(name='cbc')
        cls.lab_test = LabTest.objects.create(
            category=cls.lab_category,
            name='CBC Advanced',
            price='900.00',
            is_active=True,
        )

        cls.pharmacist_user = User.objects.create_user(username='acct-pharmacist', password='testpass123')
        cls.store = PharmacyStore.objects.create(
            user=cls.pharmacist_user,
            name='Accounting Pharmacy',
            phone='9800000000',
            email='pharmacy@example.com',
        )
        cls.product = Product.objects.create(
            pharmacy=cls.store,
            category='general',
            name='Vitamin C',
            manufacturer='Karki Labs',
            price='250.00',
            stock_quantity=20,
            image=SimpleUploadedFile('vitamin.jpg', b'filecontent', content_type='image/jpeg'),
        )

    def setUp(self):
        self.client.login(username='acct-patient', password='testpass123')

    def test_appointment_booking_creates_accounting_invoice(self):
        response = self.client.post(
            reverse('Patients:patient_booking', args=[self.doctor.id]),
            {
                'time_slot_id': self.slot.id,
                'appointment_date': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'reason': 'Consultation',
                'symptoms': 'Fever',
                'location': 'Kathmandu',
                'contact_number': '9800000000',
            },
        )

        self.assertEqual(response.status_code, 302)
        appointment = Appointment.objects.get()
        billing_record = BillingRecord.objects.get(appointment=appointment)
        self.assertEqual(billing_record.source_type, 'appointment')
        self.assertEqual(str(billing_record.total_amount), '1200.00')

    def test_lab_booking_creates_accounting_invoice(self):
        cart = LabCart.objects.create(user=self.patient_user)
        LabCartItem.objects.create(cart=cart, test=self.lab_test)

        response = self.client.post(
            reverse('Laboratory:book-tests'),
            {
                'booking_type': 'walk_in',
                'preferred_date': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'notes': 'Morning collection',
            },
        )

        self.assertEqual(response.status_code, 302)
        billing_record = BillingRecord.objects.get(source_type='laboratory')
        self.assertEqual(billing_record.patient, self.patient)
        self.assertEqual(str(billing_record.total_amount), '900.00')

    def test_pharmacy_checkout_creates_accounting_invoice(self):
        cart = Cart.objects.create(user=self.patient_user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)

        response = self.client.post(
            reverse('Pharmacy:checkout'),
            {
                'first_name': 'Patient',
                'last_name': 'User',
                'email': 'patient@example.com',
                'phone': '9800000000',
                'shipping_address': 'Kathmandu',
                'order_notes': 'Deliver fast',
                'payment_method': 'credit_card',
            },
        )

        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        billing_record = BillingRecord.objects.get(pharmacy_order=order)
        self.assertEqual(billing_record.source_type, 'pharmacy')
        self.assertEqual(str(billing_record.total_amount), '500.00')

    def test_patient_can_view_and_download_invoice_reports(self):
        appointment = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            time_slot=self.slot,
            appointment_date=timezone.now() + timedelta(days=1),
            first_name='Patient',
            last_name='User',
            status='pending',
        )
        billing_record = sync_appointment_billing(appointment)

        response = self.client.get(reverse('Accounting:patient-invoices'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, billing_record.invoice_number)
        self.assertContains(response, self.patient.unique_identifier)

        response = self.client.get(reverse('Accounting:invoice-detail', args=[billing_record.invoice_number]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, billing_record.invoice_number)

        response = self.client.get(reverse('Accounting:download-invoice', args=[billing_record.invoice_number]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')

        response = self.client.get(reverse('Accounting:download-statement'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
