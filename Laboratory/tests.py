from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Authentications.models import UserProfile
from Laboratory.models import (
    LabBooking,
    LabCart,
    LabCartItem,
    LabReport,
    LabTest,
    TestCategory,
)
from Patients.models import Patient


class LaboratoryFlowsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.patient_user = User.objects.create_user(username='lab-patient', password='testpass123')
        UserProfile.objects.create(user=cls.patient_user, role='patient')
        cls.patient = Patient.objects.create(user=cls.patient_user)

        cls.other_user = User.objects.create_user(username='other-patient', password='testpass123')
        UserProfile.objects.create(user=cls.other_user, role='patient')
        Patient.objects.create(user=cls.other_user)

        cls.category = TestCategory.objects.create(name='cbc')
        cls.test_item = LabTest.objects.create(
            category=cls.category,
            name='CBC Basic',
            price='750.00',
            is_active=True,
        )

    def test_lab_home_uses_root_route(self):
        response = self.client.get(reverse('Laboratory:lab-home'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(reverse('Laboratory:lab-home'), '/laboratory/')

    def test_lab_booking_requires_valid_date_and_home_collection_address(self):
        cart = LabCart.objects.create(user=self.patient_user)
        LabCartItem.objects.create(cart=cart, test=self.test_item)
        self.client.login(username='lab-patient', password='testpass123')
        booking_url = reverse('Laboratory:book-tests')

        response = self.client.post(
            booking_url,
            {
                'booking_type': 'home_collection',
                'preferred_date': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'collection_address': '',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(LabBooking.objects.count(), 0)

        response = self.client.post(
            booking_url,
            {
                'booking_type': 'walk_in',
                'preferred_date': (timezone.localdate() - timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(LabBooking.objects.count(), 0)

        response = self.client.post(
            booking_url,
            {
                'booking_type': 'home_collection',
                'preferred_date': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'collection_address': 'Koteshwor, Kathmandu',
                'notes': 'Morning preferred',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(LabBooking.objects.count(), 1)

    def test_report_is_only_visible_to_booking_owner(self):
        booking = LabBooking.objects.create(
            user=self.patient_user,
            patient=self.patient,
            preferred_date=timezone.localdate(),
            total_amount='750.00',
        )
        booking.tests.add(self.test_item)
        LabReport.objects.create(
            booking=booking,
            report_date=timezone.localdate(),
            status='ready',
        )

        self.client.login(username='other-patient', password='testpass123')
        response = self.client.get(reverse('Laboratory:view-report', args=[booking.booking_id]))

        self.assertEqual(response.status_code, 404)
