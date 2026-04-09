from django.contrib import admin
from Patients.models import (
    Patient, PatientMedication, FamilyMember,
    Appointment, MedicalRecord, Prescription, PrescriptionItem,
    Billing, BillingItem, Review, PaymentMethod,
)


class PatientMedicationInline(admin.TabularInline):
    model = PatientMedication
    extra = 1


class FamilyMemberInline(admin.TabularInline):
    model = FamilyMember
    extra = 1


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 1


class BillingItemInline(admin.TabularInline):
    model = BillingItem
    extra = 1
@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    # 1. Fixed list_display to include the username from the related User model
    list_display = ['get_username', 'get_unique_id', 'gender', 'age', 'blood_type', 'is_active', 'created_at']
    
    # 2. Fixed list_filter (these fields exist in your model)
    list_filter = ['gender', 'blood_type', 'is_active', 'has_insurance', 'is_pregnant']
    
    # 3. Fixed search_fields to look into the related User model
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'user__email', 'user__profile__unique_id', 'city', 'country']
    
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Info', {
            'fields': (
                'user', 'gender', 'age', 'date_of_birth', 
                # 'profile_image', # Removed: This field is missing in your Model
            ),
        }),
        ('Health Details', {
            'fields': (
                'blood_type', ('weight', 'weight_unit'), ('height', 'height_unit'),
                'heart_rate', 'blood_pressure', 'glucose_level', 'allergies','bmi','body_temperature','SpO2',
            ),
        }),
        ('Medical Conditions', {
            'fields': (
                'is_pregnant', 'pregnancy_month',
                'has_pre_existing_conditions', 'pre_existing_conditions',
                'is_on_medication',
            ),
        }),
        ('Address & Other', {
            'fields': (
                'address', 'city', 'state', 'country',
                'other_information', 'has_insurance', 'is_active',
            ),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
    
    # Helper method to show the username in the list view
    def get_username(self, obj):
        return obj.user.username
    get_username.short_description = 'Patient User'

    def get_unique_id(self, obj):
        return obj.unique_identifier
    get_unique_id.short_description = 'Patient ID'


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['patient', 'patient_unique_id', 'doctor', 'patient_type', 'ward_name', 'appointment_for', 'student_name', 'nominee_name', 'status', 'appointment_date', 'has_insurance']
    list_filter = ['status', 'appointment_for', 'has_insurance']
    search_fields = [
        'patient__user__first_name',
        'patient__user__last_name',
        'patient__user__profile__unique_id',
        'doctor__display_name',
        'doctor__user__first_name',
        'contact_number',
        'patient_type',
        'ward_name',
        'student_name',
        'student_contact_number',
        'nominee_name',
        'nominee_contact_number',
    ]
    date_hierarchy = 'appointment_date'
    readonly_fields = ['created_at', 'updated_at']

    def patient_unique_id(self, obj):
        return obj.patient_unique_id
    patient_unique_id.short_description = 'Patient ID'


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ['patient', 'title', 'doctor', 'hospital_name', 'date']
    list_filter = ['date']
    search_fields = ['patient__user__first_name', 'patient__user__profile__unique_id', 'title', 'hospital_name']
    readonly_fields = ['created_at']


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ['patient', 'doctor', 'date', 'created_at']
    search_fields = ['patient__user__first_name', 'patient__user__last_name', 'patient__user__profile__unique_id']
    readonly_fields = ['created_at']
    inlines = [PrescriptionItemInline]


@admin.register(Billing)
class BillingAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'patient', 'doctor', 'date', 'total_amount']
    search_fields = ['invoice_number', 'patient__user__first_name', 'patient__user__last_name', 'patient__user__profile__unique_id']
    readonly_fields = ['created_at']
    inlines = [BillingItemInline]

    def total_amount(self, obj):
        return obj.total_amount
    total_amount.short_description = 'Total Amount'


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['patient', 'doctor', 'rating', 'created_at']
    list_filter = ['rating']
    search_fields = ['patient__user__first_name', 'patient__user__profile__unique_id', 'doctor__display_name', 'comment']
    readonly_fields = ['created_at']


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ['patient', 'gateway', 'card_holder_name', 'is_default']
    list_filter = ['gateway', 'is_default']
    search_fields = ['patient__user__first_name', 'patient__user__last_name', 'patient__user__profile__unique_id', 'card_holder_name']
