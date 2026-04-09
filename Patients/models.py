from django.db import models
from django.contrib.auth.models import User
from django.templatetags.static import static
from django.utils import timezone
from datetime import timedelta


class Patient(models.Model):
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
    ]

    BLOOD_TYPE_CHOICES = [
        ('O+ve', 'O+ve'),
        ('O-ve', 'O-ve'),
        ('A+ve', 'A+ve'),
        ('A-ve', 'A-ve'),
        ('B+ve', 'B+ve'),
        ('B-ve', 'B-ve'),
        ('AB+ve', 'AB+ve'),
        ('AB-ve', 'AB-ve'),
    ]

    WEIGHT_UNIT_CHOICES = [
        ('kg', 'KG'),
        ('lbs', 'LBS'),
    ]

    HEIGHT_UNIT_CHOICES = [
        ('cm', 'CM'),
        ('feet', 'FEET'),
        ('inch', 'INCH'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    favourite_doctors = models.ManyToManyField('Doctors.Doctor', blank=True, related_name='favourited_by')
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    age = models.PositiveIntegerField(null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    blood_type = models.CharField(max_length=10, choices=BLOOD_TYPE_CHOICES, blank=True)
    weight = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    weight_unit = models.CharField(max_length=5, choices=WEIGHT_UNIT_CHOICES, default='kg')
    height = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    height_unit = models.CharField(max_length=5, choices=HEIGHT_UNIT_CHOICES, default='cm')
    heart_rate = models.CharField(max_length=50, blank=True)
    blood_pressure = models.CharField(max_length=50, blank=True)
    glucose_level = models.CharField(max_length=50, blank=True)
    body_temperature = models.CharField(max_length=50, blank=True)
    bmi= models.CharField(max_length=50, blank=True)
    SpO2 = models.CharField(max_length=50, blank=True)
    allergies = models.TextField(blank=True)
    is_pregnant = models.BooleanField(default=False)
    pregnancy_month = models.PositiveIntegerField(null=True, blank=True)
    has_pre_existing_conditions = models.BooleanField(default=False)
    pre_existing_conditions = models.TextField(blank=True, help_text="Comma-separated conditions")
    is_on_medication = models.BooleanField(default=False)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    other_information = models.TextField(blank=True)
    has_insurance = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def display_name(self):
        return self.user.get_full_name() or self.user.username

    @property
    def profile_image_url(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.profile_image:
            return profile.profile_image.url
        return static('assets/img/patients/patient-default.jpg')

    @property
    def unique_identifier(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.unique_id:
            return profile.unique_id
        if self.pk:
            return f"PT{self.pk:06d}"
        return "PT000000"

    @property
    def phone_number(self):
        profile = getattr(self.user, 'profile', None)
        return getattr(profile, 'phone', '') if profile else ''

    def __str__(self):
        return f"Patient: {self.user.username}"  

    class Meta:
        ordering = ['-created_at']
    

class PatientMedication(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='medications')
    medicine_name = models.CharField(max_length=300)
    dosage = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.patient} - {self.medicine_name}"


class FamilyMember(models.Model):
    RELATIONSHIP_CHOICES = [
        ('self', 'Self'),
        ('spouse', 'Spouse'),
        ('child', 'Child'),
        ('mother', 'Mother'),
        ('father', 'Father'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='family_members')
    relationship = models.CharField(max_length=20, choices=RELATIONSHIP_CHOICES)
    is_selected = models.BooleanField(default=False)
    count = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.patient} - {self.get_relationship_display()}"


class Dependent(models.Model):
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='dependents')
    name = models.CharField(max_length=200)
    relationship = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    age = models.PositiveIntegerField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    photo = models.ImageField(upload_to='patients/dependents/', blank=True)

    def __str__(self):
        return f"{self.name} ({self.relationship} of {self.patient})"


class Appointment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('upcoming', 'Upcoming'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    APPOINTMENT_FOR_CHOICES = [
        ('self', 'Self'),
        ('student', 'Student'),
        ('dependent', 'Dependent'),
    ]

    PATIENT_TYPE_CHOICES = [
        ('opd', 'OPD'),
        ('ipd', 'IPD / Ward'),
        ('emergency', 'Emergency'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments')
    doctor = models.ForeignKey(
        'Doctors.Doctor', on_delete=models.CASCADE, related_name='patient_appointments',
    )
    time_slot = models.ForeignKey(
        'Doctors.TimeSlot', on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments',
    )
    appointment_for = models.CharField(max_length=20, choices=APPOINTMENT_FOR_CHOICES, default='self')
    dependent = models.ForeignKey(
        Dependent, on_delete=models.SET_NULL, null=True, blank=True, related_name='appointments',
    )
    first_name= models.CharField(max_length=200, blank=True)
    last_name= models.CharField(max_length=200, blank=True)
    location = models.CharField(max_length=300, blank=True)
    contact_number = models.CharField(max_length=20, blank=True)
    patient_type = models.CharField(max_length=20, choices=PATIENT_TYPE_CHOICES, default='opd')
    ward_name = models.CharField(max_length=100, blank=True)
    student_name = models.CharField(max_length=200, blank=True)
    student_age = models.PositiveIntegerField(null=True, blank=True)
    student_school_name = models.CharField(max_length=200, blank=True)
    student_class_name = models.CharField(max_length=100, blank=True)
    student_contact_number = models.CharField(max_length=20, blank=True)
    nominee_name = models.CharField(max_length=200, blank=True)
    nominee_relationship = models.CharField(max_length=100, blank=True)
    nominee_contact_number = models.CharField(max_length=20, blank=True)
    has_insurance = models.BooleanField(default=False)
    reason = models.TextField(blank=True)
    attachment = models.FileField(upload_to='appointments/attachments/', blank=True)
    symptoms = models.CharField(max_length=500, blank=True, help_text="Comma-separated symptoms")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    appointment_date = models.DateTimeField()
    cancel_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_new(self):
        return self.created_at >= timezone.now() - timedelta(days=1)

    @property
    def patient_unique_id(self):
        return self.patient.unique_identifier

    @property
    def display_subject_name(self):
        if self.appointment_for == 'student' and self.student_name:
            return self.student_name
        full_name = f'{self.first_name} {self.last_name}'.strip()
        return full_name or self.patient.display_name

    @property
    def primary_contact_number(self):
        return self.student_contact_number or self.contact_number

    @property
    def display_ward_name(self):
        if self.ward_name:
            return self.ward_name
        if self.patient_type == 'opd':
            return 'OPD'
        if self.patient_type == 'emergency':
            return 'Emergency'
        return '-'

    def __str__(self):
        return f"{self.patient} - Dr. {self.doctor} on {self.appointment_date}"

    class Meta:
        ordering = ['-appointment_date']


class MedicalRecord(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='medical_records')
    doctor = models.ForeignKey(
        'Doctors.Doctor', on_delete=models.SET_NULL, null=True, related_name='patient_medical_records',
    )
    title = models.CharField(max_length=300)
    date = models.DateField()
    hospital_name = models.CharField(max_length=300, blank=True)
    symptoms = models.CharField(max_length=500, blank=True, help_text="Comma-separated symptoms")
    report = models.FileField(upload_to='patients/medical_records/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient} - {self.title}"

    class Meta:
        ordering = ['-date']


class Prescription(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='prescriptions')
    doctor = models.ForeignKey(
        'Doctors.Doctor', on_delete=models.SET_NULL, null=True, related_name='patient_prescriptions',
    )
    date = models.DateField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription for {self.patient} by Dr. {self.doctor}"

    class Meta:
        ordering = ['-created_at']


class PrescriptionItem(models.Model):
    TYPE_CHOICES = [
        ('visit', 'Visit'),
        ('online', 'Online'),
    ]

    DURATION_CHOICES = [
        ('1_day', '1 Day'),
        ('1_week', '1 Week'),
        ('1_month', '1 Month'),
        ('3_months', '3 Months'),
        ('6_months', '6 Months'),
    ]

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=300)
    medication_type = models.CharField(max_length=20, choices=TYPE_CHOICES, blank=True)
    dosage = models.CharField(max_length=200, blank=True)
    frequency = models.CharField(max_length=200, blank=True)
    duration = models.CharField(max_length=20, choices=DURATION_CHOICES, blank=True)
    instruction = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} - {self.dosage}"


class Billing(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='billings')
    doctor = models.ForeignKey(
        'Doctors.Doctor', on_delete=models.SET_NULL, null=True, related_name='patient_billings',
    )
    invoice_number = models.CharField(max_length=50, unique=True)
    date = models.DateField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_amount(self):
        return self.items.aggregate(total=models.Sum('amount'))['total'] or 0

    def __str__(self):
        return f"{self.invoice_number} - {self.patient}"

    class Meta:
        ordering = ['-created_at']


class BillingItem(models.Model):
    billing = models.ForeignKey(Billing, on_delete=models.CASCADE, related_name='items')
    title = models.CharField(max_length=300)
    amount = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.title} - {self.amount}"


class Review(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='reviews')
    doctor = models.ForeignKey(
        'Doctors.Doctor', on_delete=models.CASCADE, related_name='patient_reviews',
    )
    rating = models.PositiveIntegerField(default=1)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient} rated Dr. {self.doctor} - {self.rating}/5"

    class Meta:
        ordering = ['-created_at']
        unique_together = ['patient', 'doctor']


class PaymentMethod(models.Model):
    GATEWAY_CHOICES = [
        ('card', 'Card'),
        ('paypal', 'PayPal'),
        ('bank', 'Bank Transfer'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='payment_methods')
    gateway = models.CharField(max_length=20, choices=GATEWAY_CHOICES)
    card_holder_name = models.CharField(max_length=200, blank=True)
    card_number = models.CharField(max_length=20, blank=True)
    expire_date = models.DateField(null=True, blank=True)
    branch = models.CharField(max_length=200, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.patient} - {self.get_gateway_display()}"
