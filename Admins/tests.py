from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Authentications.models import UserProfile
from Doctors.models import Doctor
from Laboratory.models import LabBooking, TestCategory
from MainApps.models import ClinicDetail, Hospital, Nurse, SiteSettings, StaffMember, Ward
from Patients.models import Appointment, Patient
from Pharmacy.models import PharmacyStore, Product


class AdminDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_user(username='admin-user', password='testpass123')
        UserProfile.objects.create(user=cls.admin_user, role='admin')

        cls.patient_user = User.objects.create_user(username='admin-patient', password='testpass123')
        UserProfile.objects.create(user=cls.patient_user, role='patient')
        cls.patient = Patient.objects.create(user=cls.patient_user)

        cls.doctor_user = User.objects.create_user(username='admin-doctor', password='testpass123')
        UserProfile.objects.create(user=cls.doctor_user, role='doctor')
        cls.doctor = Doctor.objects.create(user=cls.doctor_user, display_name='Admin Doctor')

        cls.hospital = Hospital.objects.create(
            name='Karki General Hospital',
            location='Kathmandu',
            hospital_type='hospital',
        )
        cls.ward = Ward.objects.create(name='Emergency Ward', ward_type='Emergency', floor='1')
        cls.nurse = Nurse.objects.create(
            full_name='Sita Nurse',
            hospital=cls.hospital,
            assigned_ward=cls.ward,
            phone='9800002222',
            years_of_experience=4,
            shift='day',
            status='on_duty',
        )
        cls.staff_member = StaffMember.objects.create(
            full_name='Ram Staff',
            hospital=cls.hospital,
            assigned_ward=cls.ward,
            department='Front Desk',
            role_title='Reception Officer',
            phone='9800003333',
            shift='morning',
            status='active',
        )

        Appointment.objects.create(
            patient=cls.patient,
            doctor=cls.doctor,
            appointment_date=timezone.now(),
            first_name='Patient',
            last_name='User',
            status='pending',
        )
        LabBooking.objects.create(
            user=cls.patient_user,
            patient=cls.patient,
            preferred_date=timezone.localdate(),
            total_amount='1000.00',
        )

        pharmacist = User.objects.create_user(username='admin-pharmacist', password='testpass123')
        store = PharmacyStore.objects.create(
            user=pharmacist,
            name='Admin Pharmacy',
            phone='9800000000',
            email='admin-pharmacy@example.com',
        )
        Product.objects.create(
            pharmacy=store,
            category='general',
            name='Paracetamol',
            manufacturer='Karki Labs',
            price='50.00',
            stock_quantity=20,
        )

    def test_admin_dashboard_blocks_non_admin_user(self):
        self.client.login(username='admin-patient', password='testpass123')

        response = self.client.get(reverse('Admins:admin_dashboard'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/')

    def test_admin_dashboard_renders_live_metrics(self):
        self.client.login(username='admin-user', password='testpass123')

        response = self.client.get(reverse('Admins:admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_doctors_count'], 1)
        self.assertEqual(response.context['active_patients_count'], 1)
        self.assertEqual(response.context['appointments_count'], 1)
        self.assertEqual(response.context['nurse_count'], 1)
        self.assertEqual(response.context['nurses_on_duty_count'], 1)
        self.assertEqual(response.context['active_staff_count'], 1)
        self.assertEqual(response.context['opd_ticket_count'], 1)
        self.assertEqual(response.context['emergency_ticket_count'], 0)
        self.assertEqual(response.context['lab_bookings_count'], 1)
        self.assertEqual(response.context['lab_tests_count'], 0)
        self.assertEqual(response.context['lab_reports_count'], 0)
        self.assertEqual(response.context['pharmacy_products_count'], 1)
        self.assertContains(response, 'Hospital Management')
        self.assertContains(response, 'Doctor Appointment Tickets')

    def test_admin_can_manage_clinic_records_from_custom_dashboard(self):
        self.client.login(username='admin-user', password='testpass123')

        create_response = self.client.post(
            reverse('Admins:management-create', kwargs={'slug': 'clinics'}),
            {
                'name': 'Karki City Clinic',
                'location': 'Kathmandu',
                'address': 'Putalisadak',
                'phone': '9800001111',
                'whatsapp': '9800001111',
                'email': 'clinic@example.com',
                'doctor_count': 4,
                'is_active': 'on',
            },
            follow=True,
        )

        self.assertEqual(create_response.status_code, 200)
        clinic = ClinicDetail.objects.get(name='Karki City Clinic')
        self.assertEqual(clinic.location, 'Kathmandu')

        edit_response = self.client.post(
            reverse('Admins:management-edit', kwargs={'slug': 'clinics', 'pk': clinic.pk}),
            {
                'name': 'Karki City Clinic',
                'location': 'Lalitpur',
                'address': 'Jawalakhel',
                'phone': '9800001111',
                'whatsapp': '9800001111',
                'email': 'clinic@example.com',
                'doctor_count': 6,
                'is_active': 'on',
            },
            follow=True,
        )

        self.assertEqual(edit_response.status_code, 200)
        clinic.refresh_from_db()
        self.assertEqual(clinic.location, 'Lalitpur')
        self.assertEqual(clinic.doctor_count, 6)

        delete_response = self.client.post(
            reverse('Admins:management-delete', kwargs={'slug': 'clinics', 'pk': clinic.pk}),
            follow=True,
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(ClinicDetail.objects.filter(pk=clinic.pk).exists())

    def test_site_settings_create_redirects_to_existing_singleton_record(self):
        self.client.login(username='admin-user', password='testpass123')
        settings_obj = SiteSettings.objects.create(
            site_name='Karki Polyclinic',
            email='info@example.com',
            phone='9800000000',
        )

        response = self.client.get(reverse('Admins:management-create', kwargs={'slug': 'site-settings'}))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse('Admins:management-edit', kwargs={'slug': 'site-settings', 'pk': settings_obj.pk}),
        )

    def test_admin_can_manage_lab_categories_from_custom_dashboard(self):
        self.client.login(username='admin-user', password='testpass123')

        create_response = self.client.post(
            reverse('Admins:management-create', kwargs={'slug': 'lab-categories'}),
            {
                'name': 'cbc',
                'description': 'Complete blood count panel',
                'icon': 'fa-vial',
                'order': 1,
                'is_active': 'on',
            },
            follow=True,
        )

        self.assertEqual(create_response.status_code, 200)
        category = TestCategory.objects.get(name='cbc')
        self.assertEqual(category.icon, 'fa-vial')

        edit_response = self.client.post(
            reverse('Admins:management-edit', kwargs={'slug': 'lab-categories', 'pk': category.pk}),
            {
                'name': 'cbc',
                'description': 'Updated CBC group',
                'icon': 'fa-flask',
                'order': 3,
                'is_active': 'on',
            },
            follow=True,
        )

        self.assertEqual(edit_response.status_code, 200)
        category.refresh_from_db()
        self.assertEqual(category.icon, 'fa-flask')
        self.assertEqual(category.order, 3)

        delete_response = self.client.post(
            reverse('Admins:management-delete', kwargs={'slug': 'lab-categories', 'pk': category.pk}),
            follow=True,
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(TestCategory.objects.filter(pk=category.pk).exists())

    def test_admin_can_manage_nurse_records_from_custom_dashboard(self):
        self.client.login(username='admin-user', password='testpass123')

        create_response = self.client.post(
            reverse('Admins:management-create', kwargs={'slug': 'nurses'}),
            {
                'full_name': 'Mina Nurse',
                'hospital': self.hospital.pk,
                'assigned_ward': self.ward.pk,
                'phone': '9800004444',
                'email': 'mina.nurse@example.com',
                'qualification': 'BSc Nursing',
                'specialization': 'Emergency',
                'years_of_experience': 3,
                'shift': 'night',
                'status': 'on_duty',
                'joined_date': timezone.localdate().isoformat(),
                'is_active': 'on',
                'notes': 'Night emergency coverage',
            },
            follow=True,
        )

        self.assertEqual(create_response.status_code, 200)
        nurse = Nurse.objects.get(full_name='Mina Nurse')
        self.assertEqual(nurse.specialization, 'Emergency')

        edit_response = self.client.post(
            reverse('Admins:management-edit', kwargs={'slug': 'nurses', 'pk': nurse.pk}),
            {
                'full_name': 'Mina Nurse',
                'hospital': self.hospital.pk,
                'assigned_ward': self.ward.pk,
                'phone': '9800005555',
                'email': 'mina.nurse@example.com',
                'qualification': 'BSc Nursing',
                'specialization': 'ICU',
                'years_of_experience': 5,
                'shift': 'evening',
                'status': 'off_duty',
                'joined_date': timezone.localdate().isoformat(),
                'is_active': 'on',
                'notes': 'Shift rotated',
            },
            follow=True,
        )

        self.assertEqual(edit_response.status_code, 200)
        nurse.refresh_from_db()
        self.assertEqual(nurse.specialization, 'ICU')
        self.assertEqual(nurse.shift, 'evening')

        delete_response = self.client.post(
            reverse('Admins:management-delete', kwargs={'slug': 'nurses', 'pk': nurse.pk}),
            follow=True,
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(Nurse.objects.filter(pk=nurse.pk).exists())

    def test_admin_can_manage_staff_records_from_custom_dashboard(self):
        self.client.login(username='admin-user', password='testpass123')

        create_response = self.client.post(
            reverse('Admins:management-create', kwargs={'slug': 'staff-members'}),
            {
                'full_name': 'Kiran Staff',
                'hospital': self.hospital.pk,
                'assigned_ward': self.ward.pk,
                'department': 'Billing',
                'role_title': 'Cashier',
                'phone': '9800006666',
                'email': 'kiran.staff@example.com',
                'shift': 'day',
                'status': 'active',
                'joined_date': timezone.localdate().isoformat(),
                'is_active': 'on',
                'notes': 'Billing desk support',
            },
            follow=True,
        )

        self.assertEqual(create_response.status_code, 200)
        staff = StaffMember.objects.get(full_name='Kiran Staff')
        self.assertEqual(staff.department, 'Billing')

        edit_response = self.client.post(
            reverse('Admins:management-edit', kwargs={'slug': 'staff-members', 'pk': staff.pk}),
            {
                'full_name': 'Kiran Staff',
                'hospital': self.hospital.pk,
                'assigned_ward': self.ward.pk,
                'department': 'Laboratory',
                'role_title': 'Lab Coordinator',
                'phone': '9800007777',
                'email': 'kiran.staff@example.com',
                'shift': 'evening',
                'status': 'on_leave',
                'joined_date': timezone.localdate().isoformat(),
                'is_active': 'on',
                'notes': 'Moved to diagnostics support',
            },
            follow=True,
        )

        self.assertEqual(edit_response.status_code, 200)
        staff.refresh_from_db()
        self.assertEqual(staff.department, 'Laboratory')
        self.assertEqual(staff.role_title, 'Lab Coordinator')

        delete_response = self.client.post(
            reverse('Admins:management-delete', kwargs={'slug': 'staff-members', 'pk': staff.pk}),
            follow=True,
        )

        self.assertEqual(delete_response.status_code, 200)
        self.assertFalse(StaffMember.objects.filter(pk=staff.pk).exists())

    def test_admin_can_filter_appointment_tickets_by_visit_type_and_status(self):
        self.client.login(username='admin-user', password='testpass123')

        Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            appointment_date=timezone.now(),
            first_name='Emergency',
            last_name='Case',
            patient_type='emergency',
            status='pending',
        )

        response = self.client.get(
            reverse('Admins:management-list', kwargs={'slug': 'appointments'}),
            {'patient_type': 'emergency', 'status': 'pending'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_count'], 1)
        self.assertEqual(response.context['active_filter_count'], 2)
        self.assertContains(response, 'Emergency Case')
        self.assertNotContains(response, 'Patient User')
