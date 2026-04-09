from django.db import models
from django.core.exceptions import ValidationError
from Doctors.models import Doctor
from django.contrib.auth.models import User
from django.utils import timezone
import datetime


def _next_employee_code(model_class, prefix):
    last_code = (
        model_class.objects.filter(employee_id__startswith=prefix)
        .order_by('-employee_id')
        .values_list('employee_id', flat=True)
        .first()
    )
    if not last_code:
        return f'{prefix}0001'

    try:
        next_number = int(last_code.replace(prefix, '')) + 1
    except (TypeError, ValueError):
        next_number = model_class.objects.count() + 1
    return f'{prefix}{next_number:04d}'


class SiteSettings(models.Model):
    site_name = models.CharField(max_length=200, default='Karki Polyclinic')
    email = models.EmailField(default='info@karkipolyclinic.com')
    phone = models.CharField(max_length=20, default='+977 9800000000')
    whatsapp = models.CharField(max_length=20, blank=True)
    emergency_phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    logo = models.ImageField(upload_to='site/', blank=True)
    favicon = models.ImageField(upload_to='site/', blank=True)
    about_description = models.TextField(blank=True)
    years_of_experience = models.PositiveIntegerField(default=0)
    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)

    def __str__(self):
        return self.site_name

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"


class ClinicDetail(models.Model):
    name = models.CharField(max_length=300)
    location = models.CharField(max_length=300)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    image = models.ImageField(upload_to='clinics/', blank=True)
    doctor_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class Hospital(models.Model):
    TYPE_CHOICES = [
        ('hospital', 'Hospital'),
        ('clinic', 'Clinic'),
        ('virtual', 'Virtual'),
    ]

    name = models.CharField(max_length=300)
    location = models.CharField(max_length=300)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    image = models.ImageField(upload_to='hospitals/', blank=True)
    hospital_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default='hospital')
    accepts_appointments = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class ContactMessage(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    service = models.CharField(max_length=200, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.email}"

    class Meta:
        ordering = ['-created_at']


class PricingPlan(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration = models.CharField(max_length=50, default='monthly')
    description = models.CharField(max_length=300, blank=True)
    is_recommended = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.name} - ${self.price}/{self.duration}"

    class Meta:
        ordering = ['order']


class PricingFeature(models.Model):
    plan = models.ForeignKey(
        PricingPlan, on_delete=models.CASCADE, related_name='features')
    name = models.CharField(max_length=200)
    is_included = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.plan.name} - {self.name}"


class FAQ(models.Model):
    question = models.CharField(max_length=500)
    answer = models.TextField()
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.question

    class Meta:
        ordering = ['order']
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"


class Newsletter(models.Model):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email

    class Meta:
        ordering = ['-created_at']


class HighLightedDoctor(models.Model):
    doctor = models.ForeignKey(
        Doctor, on_delete=models.CASCADE, related_name='highlighted_entries')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Highlighted: {self.doctor.display_name}"

    class Meta:
        ordering = ['-created_at']


class Banner(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='banners/')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']



BLOOD_GROUPS = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-'),
    ]
class Donor(models.Model):

   
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    address = models.TextField()
    phone = models.CharField(max_length=15)
    last_donation_date = models.DateField(null=True, blank=True)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.blood_group})"


class BloodStock(models.Model):
    blood_group = models.CharField(
        max_length=5, choices=BLOOD_GROUPS, unique=True)
    unit = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.blood_group}: {self.unit} Units"


class DonationRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]
    donor = models.ForeignKey(Donor, on_delete=models.CASCADE)
    unit = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='Pending')
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor} - {self.unit} Units"


class BloodRequest(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]
    patient_name = models.CharField(max_length=100)
    patient_age = models.PositiveIntegerField()
    reason = models.TextField()
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    unit = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='Pending')
    hospital_name = models.CharField(max_length=255)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient_name} - {self.blood_group}"




class BirthRecord(models.Model):
    GENDER_CHOICES = [('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')]
    
    # Custom ID, e.g., BRTH-2026-001
    registration_no = models.CharField(max_length=20, unique=True, editable=False)
    baby_name = models.CharField(max_length=100, default="Newborn")
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    birth_date = models.DateTimeField(default=timezone.now)
    weight = models.DecimalField(max_digits=4, decimal_places=2, help_text="Weight in kg")
    
    mother_name = models.CharField(max_length=100)
    father_name = models.CharField(max_length=100)
    blood_group = models.CharField(max_length=5, blank=True, null=True) # Optional for newborn
    
    attending_doctor = models.CharField(max_length=100)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.registration_no:
            year = datetime.datetime.now().year
            last_record = BirthRecord.objects.filter(registration_no__contains=f'BRTH-{year}').last()
            if last_record:
                last_id = int(last_record.registration_no.split('-')[-1])
                new_id = last_id + 1
            else:
                new_id = 1
            self.registration_no = f'BRTH-{year}-{new_id:04d}'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.registration_no} - {self.baby_name}"


class DeathRecord(models.Model):
    # Custom ID, e.g., DTH-2026-001
    registration_no = models.CharField(max_length=20, unique=True, editable=False)
    patient_name = models.CharField(max_length=100)
    age_at_death = models.PositiveIntegerField()
    gender = models.CharField(max_length=10, choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')])
    
    date_of_death = models.DateTimeField()
    cause_of_death = models.TextField()
    doctor_report = models.TextField(help_text="Detailed medical report on cause")
    
    reported_by = models.CharField(max_length=100, help_text="Relative or Authority name")
    attachment = models.FileField(upload_to='death_certificates/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.registration_no:
            year = datetime.datetime.now().year
            last_record = DeathRecord.objects.filter(registration_no__contains=f'DTH-{year}').last()
            if last_record:
                last_id = int(last_record.registration_no.split('-')[-1])
                new_id = last_id + 1
            else:
                new_id = 1
            self.registration_no = f'DTH-{year}-{new_id:04d}'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.registration_no} - {self.patient_name}"





class Ambulance(models.Model):
    STATUS_CHOICES = [
        ('Available', 'Available'),
        ('On Mission', 'On Mission'),
        ('Maintenance', 'Maintenance'),
        ('Off Duty', 'Off Duty'),
    ]
    
    VEHICLE_TYPES = [
        ('Basic', 'Basic Life Support (BLS)'),
        ('Advanced', 'Advanced Life Support (ALS)'),
        ('ICU', 'ICU/Cardiac Battery'),
    ]

    vehicle_number = models.CharField(max_length=20, unique=True) # e.g., BA 2 PA 1234
    vehicle_model = models.CharField(max_length=100)
    vehicle_type = models.CharField(max_length=20, choices=VEHICLE_TYPES, default='Basic')
    
    driver_name = models.CharField(max_length=100)
    driver_contact = models.CharField(max_length=15)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Available')
    current_location = models.CharField(max_length=255, blank=True, help_text="Current base or hospital location")
    
    last_service_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.vehicle_number} ({self.status})"

class AmbulanceTrip(models.Model):
    # Links to the vehicle
    ambulance = models.ForeignKey(Ambulance, on_delete=models.CASCADE, related_name='trips')
    
    patient_name = models.CharField(max_length=100, blank=True)
    pickup_location = models.CharField(max_length=255)
    drop_location = models.CharField(max_length=255)
    
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField(null=True, blank=True)
    
    total_distance = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, help_text="Distance in KM")
    bill_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    remarks = models.TextField(blank=True)

    def clean(self):
        super().clean()

        if self.end_time and self.start_time and self.end_time < self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})

        active_trips = AmbulanceTrip.objects.filter(
            ambulance=self.ambulance,
            end_time__isnull=True,
        )
        if self.pk:
            active_trips = active_trips.exclude(pk=self.pk)

        if self.end_time is None and active_trips.exists():
            raise ValidationError({'ambulance': 'This ambulance already has an active trip.'})

    @staticmethod
    def _sync_ambulance_status(ambulance_id):
        if not ambulance_id:
            return

        has_active_trip = AmbulanceTrip.objects.filter(
            ambulance_id=ambulance_id,
            end_time__isnull=True,
        ).exists()
        Ambulance.objects.filter(
            pk=ambulance_id,
            status__in=['Available', 'On Mission'],
        ).update(status='On Mission' if has_active_trip else 'Available')

    def save(self, *args, **kwargs):
        previous_ambulance_id = None
        if self.pk:
            previous_ambulance_id = (
                AmbulanceTrip.objects.filter(pk=self.pk)
                .values_list('ambulance_id', flat=True)
                .first()
            )

        self.full_clean()
        super().save(*args, **kwargs)
        self._sync_ambulance_status(self.ambulance_id)

        if previous_ambulance_id and previous_ambulance_id != self.ambulance_id:
            self._sync_ambulance_status(previous_ambulance_id)

    def delete(self, *args, **kwargs):
        ambulance_id = self.ambulance_id
        super().delete(*args, **kwargs)
        self._sync_ambulance_status(ambulance_id)

    def __str__(self):
        return f"Trip {self.id} - {self.ambulance.vehicle_number}"

    class Meta:
        ordering = ['-start_time']
        verbose_name = "Ambulance Trip"
        verbose_name_plural = "Ambulance Trips"




class Ward(models.Model):
    WARD_TYPES = [
        ('General', 'General Ward'),
        ('Emergency', 'Emergency'),
        ('ICU', 'ICU'),
        ('CCU', 'CCU'),
        ('Maternity', 'Maternity'),
        ('Post-Op', 'Post-Operative'),
    ]
    name = models.CharField(max_length=100)
    ward_type = models.CharField(max_length=20, choices=WARD_TYPES)
    floor = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.name} ({self.ward_type})"

class Bed(models.Model):
    BED_TYPES = [
        ('Standard', 'Standard'),
        ('Semi-Deluxe', 'Semi-Deluxe'),
        ('Deluxe', 'Deluxe'),
        ('Ventilator', 'Ventilator'),
    ]
    ward = models.ForeignKey(Ward, on_delete=models.CASCADE, related_name='beds')
    bed_number = models.CharField(max_length=20, unique=True) # e.g., ICU-01
    bed_type = models.CharField(max_length=20, choices=BED_TYPES, default='Standard')
    is_occupied = models.BooleanField(default=False)
    price_per_day = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.bed_number} - {self.ward.name}"

class BedAllotment(models.Model):
    # If you have a Patient model, use ForeignKey(Patient)
    patient_name = models.CharField(max_length=100) 
    bed = models.ForeignKey(Bed, on_delete=models.CASCADE)
    allotment_date = models.DateTimeField(default=timezone.now)
    discharge_date = models.DateTimeField(null=True, blank=True)
    
    reason_for_admission = models.TextField()
    is_active = models.BooleanField(default=True)

    def clean(self):
        super().clean()

        if self.discharge_date and self.discharge_date < self.allotment_date:
            raise ValidationError({'discharge_date': 'Discharge date must be after the allotment date.'})

        active_allotments = BedAllotment.objects.filter(
            bed=self.bed,
            is_active=True,
        )
        if self.pk:
            active_allotments = active_allotments.exclude(pk=self.pk)

        if self.is_active and active_allotments.exists():
            raise ValidationError({'bed': 'This bed is already allotted to another active patient.'})

    @staticmethod
    def _sync_bed_status(bed_id):
        if not bed_id:
            return

        has_active_allotment = BedAllotment.objects.filter(
            bed_id=bed_id,
            is_active=True,
        ).exists()
        Bed.objects.filter(pk=bed_id).update(is_occupied=has_active_allotment)

    def save(self, *args, **kwargs):
        previous_bed_id = None
        if self.pk:
            previous_bed_id = (
                BedAllotment.objects.filter(pk=self.pk)
                .values_list('bed_id', flat=True)
                .first()
            )

        if self.discharge_date and self.discharge_date <= timezone.now():
            self.is_active = False

        self.full_clean()
        super().save(*args, **kwargs)
        self._sync_bed_status(self.bed_id)

        if previous_bed_id and previous_bed_id != self.bed_id:
            self._sync_bed_status(previous_bed_id)

    def delete(self, *args, **kwargs):
        bed_id = self.bed_id
        super().delete(*args, **kwargs)
        self._sync_bed_status(bed_id)

    def __str__(self):
        return f"{self.patient_name} - Bed: {self.bed.bed_number}"


class Nurse(models.Model):
    SHIFT_CHOICES = [
        ('day', 'Day Shift'),
        ('evening', 'Evening Shift'),
        ('night', 'Night Shift'),
        ('rotational', 'Rotational'),
    ]

    STATUS_CHOICES = [
        ('on_duty', 'On Duty'),
        ('off_duty', 'Off Duty'),
        ('leave', 'On Leave'),
        ('inactive', 'Inactive'),
    ]

    employee_id = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    full_name = models.CharField(max_length=120)
    hospital = models.ForeignKey(
        Hospital,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nurses',
    )
    assigned_ward = models.ForeignKey(
        Ward,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='nurses',
    )
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    qualification = models.CharField(max_length=120, blank=True)
    specialization = models.CharField(max_length=120, blank=True)
    years_of_experience = models.PositiveIntegerField(default=0)
    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='day')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='on_duty')
    joined_date = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.employee_id:
            self.employee_id = _next_employee_code(Nurse, 'NRS')
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.employee_id} - {self.full_name}'

    class Meta:
        ordering = ['full_name']


class StaffMember(models.Model):
    SHIFT_CHOICES = [
        ('morning', 'Morning Shift'),
        ('day', 'Day Shift'),
        ('evening', 'Evening Shift'),
        ('night', 'Night Shift'),
        ('rotational', 'Rotational'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('on_leave', 'On Leave'),
        ('inactive', 'Inactive'),
    ]

    employee_id = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    full_name = models.CharField(max_length=120)
    hospital = models.ForeignKey(
        Hospital,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_members',
    )
    assigned_ward = models.ForeignKey(
        Ward,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='staff_members',
    )
    department = models.CharField(max_length=120)
    role_title = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    shift = models.CharField(max_length=20, choices=SHIFT_CHOICES, default='day')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    joined_date = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.employee_id:
            self.employee_id = _next_employee_code(StaffMember, 'STF')
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.employee_id} - {self.full_name}'

    class Meta:
        ordering = ['full_name']
