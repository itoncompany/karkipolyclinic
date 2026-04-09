from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from MainApps.models import Ambulance, AmbulanceTrip, Bed, BedAllotment, SiteSettings, Ward


class HomePageTests(TestCase):
    def test_home_page_renders_with_default_site_settings(self):
        response = self.client.get(reverse('MainApps:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Karki Polyclinic')
        self.assertContains(response, reverse('Pharmacy:shop-products'))

    def test_home_page_uses_saved_site_settings(self):
        SiteSettings.objects.create(
            site_name='Modern Karki Clinic',
            email='hello@example.com',
            phone='9801111111',
            emergency_phone='9802222222',
        )

        response = self.client.get(reverse('MainApps:home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Modern Karki Clinic')
        self.assertContains(response, '+977 9801111111')


class OperationalModelTests(TestCase):
    def test_ambulance_status_follows_active_trip_lifecycle(self):
        ambulance = Ambulance.objects.create(
            vehicle_number='BA-1-CHA-1234',
            vehicle_model='Force Traveller',
            vehicle_type='Basic',
            driver_name='Ram Driver',
            driver_contact='9800002222',
            status='Available',
        )

        trip = AmbulanceTrip.objects.create(
            ambulance=ambulance,
            patient_name='Emergency Patient',
            pickup_location='Baneshwor',
            drop_location='Karki Polyclinic',
        )

        ambulance.refresh_from_db()
        self.assertEqual(ambulance.status, 'On Mission')

        trip.end_time = timezone.now()
        trip.save()

        ambulance.refresh_from_db()
        self.assertEqual(ambulance.status, 'Available')

    def test_bed_occupancy_updates_with_allotment_state(self):
        ward = Ward.objects.create(name='Ward A', ward_type='General', floor='1')
        bed = Bed.objects.create(
            ward=ward,
            bed_number='GEN-01',
            bed_type='Standard',
            price_per_day='1500.00',
        )

        allotment = BedAllotment.objects.create(
            patient_name='Bed Patient',
            bed=bed,
            reason_for_admission='Observation',
        )

        bed.refresh_from_db()
        self.assertTrue(bed.is_occupied)

        allotment.is_active = False
        allotment.discharge_date = timezone.now()
        allotment.save()

        bed.refresh_from_db()
        self.assertFalse(bed.is_occupied)

    def test_bed_cannot_have_multiple_active_allotments(self):
        ward = Ward.objects.create(name='Ward B', ward_type='ICU', floor='2')
        bed = Bed.objects.create(
            ward=ward,
            bed_number='ICU-01',
            bed_type='Ventilator',
            price_per_day='4500.00',
        )

        BedAllotment.objects.create(
            patient_name='Primary Patient',
            bed=bed,
            reason_for_admission='ICU Support',
        )

        with self.assertRaises(ValidationError):
            BedAllotment.objects.create(
                patient_name='Second Patient',
                bed=bed,
                reason_for_admission='Conflicting Assignment',
            )
