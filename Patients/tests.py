from datetime import time, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Authentications.models import UserProfile
from Doctors.models import Doctor, TimeSlot
from Patients.models import Appointment, Patient


class PatientFlowsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.patient_user = User.objects.create_user(username='patient-user', password='testpass123')
        UserProfile.objects.create(user=cls.patient_user, role='patient')
        cls.patient = Patient.objects.create(user=cls.patient_user, address='Kathmandu')

        cls.doctor_user = User.objects.create_user(username='doctor-user', password='testpass123')
        UserProfile.objects.create(user=cls.doctor_user, role='doctor')
        cls.doctor = Doctor.objects.create(user=cls.doctor_user, display_name='Nabin Doctor', is_active=True)
        cls.slot = TimeSlot.objects.create(
            doctor=cls.doctor,
            day='monday',
            start_time=time(10, 0),
            end_time=time(10, 30),
            is_available=True,
        )

    def test_patient_dashboard_blocks_non_patient_user(self):
        self.client.login(username='doctor-user', password='testpass123')

        response = self.client.get(reverse('Patients:patient_dashboard'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/')

    def test_patient_booking_rejects_past_dates_and_duplicates(self):
        self.client.login(username='patient-user', password='testpass123')

        past_date = (timezone.localdate() - timedelta(days=1)).isoformat()
        future_date = (timezone.localdate() + timedelta(days=1)).isoformat()
        booking_url = reverse('Patients:patient_booking', args=[self.doctor.id])

        response = self.client.post(
            booking_url,
            {
                'time_slot_id': self.slot.id,
                'appointment_date': past_date,
                'symptoms': 'Fever',
                'reason': 'Consultation',
                'contact_number': '9800000000',
                'location': 'Kathmandu',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Appointment.objects.count(), 0)

        response = self.client.post(
            booking_url,
            {
                'time_slot_id': self.slot.id,
                'appointment_date': future_date,
                'symptoms': 'Fever',
                'reason': 'Consultation',
                'contact_number': '9800000000',
                'location': 'Kathmandu',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_patient_can_book_student_appointment_with_nominee_details(self):
        self.client.login(username='patient-user', password='testpass123')
        booking_url = reverse('Patients:patient_booking', args=[self.doctor.id])

        response = self.client.post(
            booking_url,
            {
                'time_slot_id': self.slot.id,
                'appointment_date': (timezone.localdate() + timedelta(days=2)).isoformat(),
                'appointment_for': 'student',
                'patient_type': 'ipd',
                'ward_name': 'Ward B',
                'symptoms': 'Fever',
                'reason': 'School health consultation',
                'contact_number': '9800000000',
                'location': 'Kathmandu',
                'student_name': 'Aarav Student',
                'student_age': '12',
                'student_school_name': 'Karki Academy',
                'student_class_name': 'Grade 7',
                'student_contact_number': '9811111111',
                'nominee_name': 'Parent One',
                'nominee_relationship': 'Father',
                'nominee_contact_number': '9822222222',
            },
        )

        self.assertEqual(response.status_code, 302)
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.appointment_for, 'student')
        self.assertEqual(appointment.student_name, 'Aarav Student')
        self.assertEqual(appointment.student_age, 12)
        self.assertEqual(appointment.student_school_name, 'Karki Academy')
        self.assertEqual(appointment.nominee_name, 'Parent One')
        self.assertEqual(appointment.nominee_contact_number, '9822222222')
        self.assertEqual(appointment.patient_unique_id, self.patient.unique_identifier)
        self.assertEqual(appointment.patient_type, 'ipd')
        self.assertEqual(appointment.ward_name, 'Ward B')
