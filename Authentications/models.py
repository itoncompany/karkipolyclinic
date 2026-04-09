import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import random

class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('doctor', 'Doctor'),
        ('patient', 'Patient'),
        ('admin', 'Admin'),
        ('pharmacist', 'Pharmacist'),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='profile')
    phone = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    unique_id = models.CharField(max_length=8, unique=True, blank=True, editable=False)
    profile_image = models.ImageField(upload_to='profiles/', blank=True)
    is_phone_verified = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    remember_me = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def generate_unique_id(self):
        prefix_map = {
            'doctor': 'DR',
            'patient': 'PT',
            'admin': 'AD',
            'pharmacist': 'PH',
        }

        prefix = prefix_map.get(self.role, 'US')
        return f"{prefix}{random.randint(100000, 999999)}"

    def save(self, *args, **kwargs):
        if not self.unique_id:
            while True:
                new_id = self.generate_unique_id()
                if not UserProfile.objects.filter(unique_id=new_id).exists():
                    self.unique_id = new_id
                    break
        super().save(*args, **kwargs)

    def get_profile_image(self):
        if self.profile_image:
            return self.profile_image.url
        return ''

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

class OTP(models.Model):
    OTP_TYPE_CHOICES = [
        ('email', 'Email'),
        ('phone', 'Phone'),
    ]

    PURPOSE_CHOICES = [
        ('login', 'Login'),
        ('registration', 'Registration'),
        ('password_reset', 'Password Reset'),
        ('phone_verification', 'Phone Verification'),
        ('email_verification', 'Email Verification'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='otps')
    otp_code = models.CharField(max_length=6)
    otp_type = models.CharField(max_length=10, choices=OTP_TYPE_CHOICES)
    purpose = models.CharField(max_length=20, choices=PURPOSE_CHOICES)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"OTP for {self.user.username} ({self.otp_type} - {self.purpose})"

    class Meta:
        ordering = ['-created_at']


class PasswordResetToken(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.UUIDField(default=uuid.uuid4, unique=True)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"Reset token for {self.user.username}"

    class Meta:
        ordering = ['-created_at']


class LoginActivity(models.Model):
    LOGIN_METHOD_CHOICES = [
        ('email', 'Email'),
        ('phone', 'Phone'),
        ('otp_email', 'OTP Email'),
        ('otp_phone', 'OTP Phone'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='login_activities')
    login_method = models.CharField(
        max_length=20, choices=LOGIN_METHOD_CHOICES)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    is_successful = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.login_method} at {self.created_at}"

    class Meta:
        verbose_name_plural = "Login Activities"
        ordering = ['-created_at']
