from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.templatetags.static import static
from datetime import date


class Doctor(models.Model):
    
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    AVAILABILITY_CHOICES = [
        ('available', 'I am Available Now'),
        ('not_available', 'Not Available'),
    ]
    EMPLOYMENT_CHOICES = [
        ('full_time', 'Full Time'),
        ('part_time', 'Part Time'),
        ('contract', 'Contract'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='doctor_profile')
    display_name = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=200, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    bio = models.TextField(blank=True)
    known_languages = models.CharField(max_length=500, blank=True)
    address = models.TextField(blank=True)

    availability = models.CharField(
        max_length=20,
        choices=AVAILABILITY_CHOICES,
        default='available'
    )

    accepting_new_patients = models.BooleanField(default=True)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    employment_type=models.CharField(max_length=20, choices=EMPLOYMENT_CHOICES, blank=True)
    is_active = models.BooleanField(default=True)

    # Social media
    facebook_url = models.URLField(max_length=300, blank=True)
    twitter_url = models.URLField(max_length=300, blank=True)
    linkedin_url = models.URLField(max_length=300, blank=True)
    instagram_url = models.URLField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.user.username

    class Meta:
        ordering = ['-created_at']



    @property
    def total_experience(self):
        total = sum(exp.year_of_experience or 0 for exp in self.experiences.all())
        return total

    @property
    def primary_speciality(self):
        """Returns the first speciality linked to the doctor."""
        return self.specialities.first()


    @property
    def experience_display(self):
        total = self.total_experience

        if total == 0:
            return "Fresher"
        elif total == 1:
            return "1 Year Experience"
        else:
            return f"{total} Years Experience"

    @property
    def get_display_image(self):
        """Safely gets the image from the related UserProfile."""
        if hasattr(self.user, 'profile') and self.user.profile.profile_image:
            return self.user.profile.profile_image.url
        return static('assets/img/doctors/doctor-thumb-01.jpg')

    @property
    def profile_image_url(self):
        return self.get_display_image

    @property
    def unique_identifier(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.unique_id:
            return profile.unique_id
        if self.pk:
            return f"DR{self.pk:06d}"
        return "DR000000"

    @property
    def full_name(self):
        return self.display_name or self.user.get_full_name() or self.user.username


# ===================== BLOG =====================

class Blog(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('pending', 'Pending'),
        ('inactive', 'Inactive'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='blogs')
    title = models.CharField(max_length=500)
    description = models.TextField()
    image = models.ImageField(upload_to='blog_images/', blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def image_url(self):
        if self.image:
            return self.image.url
        return static('assets/img/blog/blog-default.jpg')

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']


# ===================== SPECIALITY =====================

class DoctorSpeciality(models.Model):
    SPECIALITY_CHOICES = [
        ('cardiology', 'Cardiology'),
        ('dermatology', 'Dermatology'),
        ('neurology', 'Neurology'),
        ('pediatrics', 'Pediatrics'),
        ('orthopedics', 'Orthopedics'),
        ('psychiatry', 'Psychiatry'),
        ('radiology', 'Radiology'),
        ('surgery', 'Surgery'),
        ('urology', 'Urology'),
        ('gynecology', 'Gynecology'),
        ('ophthalmology', 'Ophthalmology'),
        ('ent', 'ENT'),
        ('other', 'Other'),
    ]

    SERVICE_CHOICES = [
        ('consultation', 'Consultation'),
        ('surgery', 'Surgery'),
        ('therapy', 'Therapy'),
        ('diagnostic', 'Diagnostic'),
        ('emergency', 'Emergency Care'),
        ('followup', 'Follow-up'),
        ('telemedicine', 'Telemedicine'),
        ('home', 'Home Visit'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='specialities')
    speciality = models.CharField(max_length=100, choices=SPECIALITY_CHOICES)
    service = models.CharField(max_length=100, choices=SERVICE_CHOICES)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    about_service = models.TextField(blank=True)

    def __str__(self):
        return f"{self.doctor} - {self.get_speciality_display()}"


# ===================== EDUCATION =====================

class Education(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='educations')
    institution = models.CharField(max_length=300)
    course = models.CharField(max_length=300)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    no_of_years = models.PositiveIntegerField(blank=True, null=True)
    description = models.TextField(blank=True)

    def clean(self):
        if self.end_date and self.start_date and self.start_date > self.end_date:
            raise ValidationError({'end_date': "End date must be after start date."})

    def save(self, *args, **kwargs):
        if self.end_date and self.start_date:
            self.no_of_years = self.end_date.year - self.start_date.year
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.course} - {self.institution}"

    class Meta:
        ordering = ['-end_date']


# ===================== EXPERIENCE =====================

class Experience(models.Model):
    EMPLOYMENT_CHOICES = [
        ('full_time', 'Full Time'),
        ('part_time', 'Part Time'),
        ('contract', 'Contract'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='experiences')
    title = models.CharField(max_length=200)
    hospital = models.CharField(max_length=300)
    year_of_experience = models.PositiveIntegerField(blank=True, null=True)
    location = models.CharField(max_length=300, blank=True)
    employment = models.CharField(max_length=20, choices=EMPLOYMENT_CHOICES)
    job_description = models.TextField(blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    currently_working = models.BooleanField(default=False)

    def clean(self):
        errors = {}
        if self.start_date:
            if not self.currently_working and not self.end_date:
                errors['end_date'] = "End date is required if not currently working."
            if self.end_date and self.start_date > self.end_date:
                errors['end_date'] = "End date must be after start date."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.currently_working:
            self.end_date = None
            if self.start_date:
                self.year_of_experience = date.today().year - self.start_date.year
        elif self.end_date and self.start_date:
            self.year_of_experience = self.end_date.year - self.start_date.year

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.hospital}"

    class Meta:
        ordering = ['-start_date']


    


# ===================== TIME SLOT =====================

class TimeSlot(models.Model):
    DAY_CHOICES = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday'),
    ]

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='time_slots')
    day = models.CharField(max_length=10, choices=DAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)

    def clean(self):
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError({'end_time': "End time must be after start time."})

    def __str__(self):
        return f"Dr. {self.doctor} - {self.get_day_display()} ({self.start_time.strftime('%I:%M %p')} - {self.end_time.strftime('%I:%M %p')})"

    class Meta:
        ordering = ['day', 'start_time']
        unique_together = ['doctor', 'day', 'start_time', 'end_time']


# ===================== NOTIFICATION =====================

class Notification(models.Model):
    TYPE_CHOICES = [
        ('appointment', 'Appointment'),
        ('cancellation', 'Cancellation'),
        ('review', 'Review'),
        ('system', 'System'),
    ]

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='system')
    title = models.CharField(max_length=300)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    link = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.recipient.username} - {self.title}"

    class Meta:
        ordering = ['-created_at']
