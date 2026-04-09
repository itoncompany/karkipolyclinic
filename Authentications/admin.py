from django.contrib import admin
from .models import UserProfile, OTP, PasswordResetToken, LoginActivity


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'unique_id','phone', 'role', 'is_phone_verified', 'is_email_verified', 'created_at']
    list_filter = ['role', 'is_phone_verified', 'is_email_verified']
    search_fields = ['user__username', 'user__email', 'unique_id', 'phone']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ['user', 'otp_code', 'otp_type', 'purpose', 'is_used', 'created_at', 'expires_at']
    list_filter = ['otp_type', 'purpose', 'is_used']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['otp_code', 'created_at']


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(admin.ModelAdmin):
    list_display = ['user', 'token', 'is_used', 'created_at', 'expires_at']
    list_filter = ['is_used']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['token', 'created_at']


@admin.register(LoginActivity)
class LoginActivityAdmin(admin.ModelAdmin):
    list_display = ['user', 'login_method', 'ip_address', 'is_successful', 'created_at']
    list_filter = ['login_method', 'is_successful']
    search_fields = ['user__username', 'ip_address']
    readonly_fields = ['created_at']
