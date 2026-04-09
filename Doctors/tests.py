from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Authentications.models import UserProfile
from Doctors.models import Doctor, TimeSlot
from Patients.models import Appointment, Patient


class DoctorFlowsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.doctor_user = User.objects.create_user(username='doctor-test', password='testpass123')
        UserProfile.objects.create(user=cls.doctor_user, role='doctor')
        cls.doctor = Doctor.objects.create(user=cls.doctor_user, display_name='Doctor Test')

        cls.patient_user = User.objects.create_user(username='patient-test', password='testpass123')
        UserProfile.objects.create(user=cls.patient_user, role='patient')
        Patient.objects.create(user=cls.patient_user)

    def test_doctor_dashboard_blocks_non_doctor_user(self):
        self.client.login(username='patient-test', password='testpass123')

        response = self.client.get(reverse('Doctors:doctor_dashboard'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/')

    def test_add_time_slot_validates_and_prevents_duplicates(self):
        self.client.login(username='doctor-test', password='testpass123')
        add_slot_url = reverse('Doctors:add_time_slot')

        response = self.client.post(
            add_slot_url,
            {'day': 'monday', 'start_time': '12:00', 'end_time': '11:00'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(TimeSlot.objects.count(), 0)

        response = self.client.post(
            add_slot_url,
            {'day': 'monday', 'start_time': '10:00', 'end_time': '11:00'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(TimeSlot.objects.count(), 1)

    def test_doctor_can_search_patient_by_unique_id_in_tracking_pages(self):
        appointment = Appointment.objects.create(
            patient=Patient.objects.get(user=self.patient_user),
            doctor=self.doctor,
            appointment_date=timezone.now() + timedelta(days=1),
            first_name='Patient',
            last_name='Test',
            status='upcoming',
            patient_type='opd',
            ward_name='OPD',
            contact_number='9800000000',
        )
        patient_unique_id = appointment.patient.unique_identifier

        self.client.login(username='doctor-test', password='testpass123')

        response = self.client.get(reverse('Doctors:appointments'), {'q': patient_unique_id})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, patient_unique_id)
        self.assertContains(response, 'Patient Test')

        response = self.client.get(reverse('Doctors:my_patients'), {'q': patient_unique_id})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, patient_unique_id)
