from django.urls import path
from Patients import views

app_name = 'Patients'

urlpatterns = [
    path('dashboard/', views.patient_dashboard, name='patient_dashboard'),
    path('patient-profile-settings/', views.patient_profile_settings, name='patient_profile_settings'),
    path('patient-booking/<int:doctor_id>/', views.patient_booking, name='patient_booking'),
    path('appointments/', views.patient_appointment, name='patient_appointment'),
    path('favourite-doctors/', views.patient_favourite_doctors, name='patient_favourite_doctors'),
    path('toggle-favourite/<int:doctor_id>/', views.toggle_favourite_doctor, name='toggle_favourite_doctor'),
    path('medical-details/', views.medical_details, name='medical_details'),
    path('medical-records/', views.medical_records, name='medical_records'),
]
