from django.urls import path
from . import views

app_name = 'Authentications'

urlpatterns = [
    # Role-specific Register & Login
    path('patient/register/', views.register_view, {'role': 'patient'}, name='patient_signup'),
    path('doctor/register/', views.register_view, {'role': 'doctor'}, name='doctor_signup'),
    path('patient/login/', views.login_view, {'role': 'patient'}, name='patient_login'),
    path('doctor/login/', views.login_view, {'role': 'doctor'}, name='doctor_login'),
    path('admin/register/', views.register_view, {'role': 'admin'}, name='admin_signup'),
    path('pharmacist/register/', views.register_view, {'role': 'pharmacist'}, name='pharmacist_signup'),
    path('admin/login/', views.login_view, {'role': 'admin'}, name='admin_login'),
    path('pharmacist/login/', views.login_view, {'role': 'pharmacist'}, name='pharmacist_login'),
    path('register/', views.register_view, {'role': 'patient'}, name='register'),
    path('login/', views.login_view, {'role': 'patient'}, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # OTP
    path('verify-otp/', views.verify_otp_view, name='verify_otp'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp'),

    # Password
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('reset-password/', views.reset_password_view, name='reset_password'),
    path('change-password/', views.change_password_view, name='change_password'),
]
