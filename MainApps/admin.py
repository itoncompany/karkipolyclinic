from django.contrib import admin
from MainApps.models import (
    SiteSettings, ClinicDetail, Hospital, ContactMessage,Ambulance,AmbulanceTrip,
    PricingPlan, PricingFeature, FAQ, Newsletter, HighLightedDoctor, Banner, Donor, BloodStock, DonationRequest, BloodRequest, BirthRecord, DeathRecord,
    Ward, Bed, BedAllotment, Nurse, StaffMember,
)


class PricingFeatureInline(admin.TabularInline):
    model = PricingFeature
    extra = 3


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = ('user', 'blood_group', 'phone',
                    'last_donation_date', 'is_available')
    list_filter = ('blood_group', 'is_available')
    search_fields = ('user__username', 'user__first_name', 'phone')


@admin.register(BloodStock)
class BloodStockAdmin(admin.ModelAdmin):
    list_display = ('blood_group', 'unit')
    list_editable = ('unit',)  # Allows quick manual adjustments


@admin.register(DonationRequest)
class DonationRequestAdmin(admin.ModelAdmin):
    list_display = ('donor', 'unit', 'status', 'date')
    list_filter = ('status', 'date')
    # Custom action to approve multiple donations at once
    actions = ['approve_donations']

    def approve_donations(self, request, queryset):
        queryset.update(status='Approved')
    approve_donations.short_description = "Mark selected requests as Approved"


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display = ('patient_name', 'blood_group', 'unit',
                    'status', 'hospital_name', 'date')
    list_filter = ('status', 'blood_group', 'date')
    search_fields = ('patient_name', 'hospital_name')
    actions = ['approve_blood_issue']

    def approve_blood_issue(self, request, queryset):
        # You could add logic here to check stock before bulk approving
        queryset.update(status='Approved')
    approve_blood_issue.short_description = "Approve blood issuance"


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['site_name', 'email', 'phone']

    def has_add_permission(self, request):
        if self.model.objects.exists():
            return False
        return super().has_add_permission(request)


@admin.register(ClinicDetail)
class ClinicDetailAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'phone', 'doctor_count', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'location']


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'hospital_type',
                    'accepts_appointments', 'is_active']
    list_filter = ['hospital_type', 'is_active', 'accepts_appointments']
    search_fields = ['name', 'location']


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'phone',
                    'service', 'is_read', 'created_at']
    list_filter = ['is_read', 'created_at']
    search_fields = ['name', 'email', 'message']
    readonly_fields = ['created_at']


@admin.register(PricingPlan)
class PricingPlanAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'duration',
                    'is_recommended', 'is_active', 'order']
    list_filter = ['is_active', 'is_recommended']
    inlines = [PricingFeatureInline]


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ['question', 'order', 'is_active']
    list_filter = ['is_active']
    search_fields = ['question', 'answer']


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ['email', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['email']


@admin.register(HighLightedDoctor)
class HighLightedDoctorAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['doctor__display_name', 'doctor__user__username']


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ['title', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['title']


@admin.register(BirthRecord)
class BirthRecordAdmin(admin.ModelAdmin):
    list_display = ('registration_no', 'baby_name',
                    'mother_name', 'birth_date', 'gender')
    list_filter = ('gender', 'birth_date')
    search_fields = ('registration_no', 'baby_name',
                     'mother_name', 'father_name')
    readonly_fields = ('registration_no', 'created_at')


@admin.register(DeathRecord)
class DeathRecordAdmin(admin.ModelAdmin):
    list_display = ('registration_no', 'patient_name',
                    'date_of_death', 'age_at_death')
    list_filter = ('gender', 'date_of_death')
    search_fields = ('registration_no', 'patient_name', 'cause_of_death')
    readonly_fields = ('registration_no', 'created_at')



@admin.register(Ambulance)
class AmbulanceAdmin(admin.ModelAdmin):
    list_display = ('vehicle_number', 'vehicle_type', 'driver_name', 'status', 'driver_contact')
    list_filter = ('status', 'vehicle_type')
    list_editable = ('status',) # Quickly change status from "Available" to "On Mission"
    search_fields = ('vehicle_number', 'driver_name', 'driver_contact')

@admin.register(AmbulanceTrip)
class AmbulanceTripAdmin(admin.ModelAdmin):
    list_display = ('ambulance', 'patient_name', 'pickup_location', 'drop_location', 'start_time')
    list_filter = ('start_time', 'ambulance')
    search_fields = ('patient_name', 'pickup_location', 'drop_location')


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ('name', 'ward_type', 'floor')
    list_filter = ('ward_type', 'floor')
    search_fields = ('name', 'floor')


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ('bed_number', 'ward', 'bed_type', 'is_occupied', 'price_per_day')
    list_filter = ('bed_type', 'is_occupied', 'ward')
    search_fields = ('bed_number', 'ward__name')


@admin.register(BedAllotment)
class BedAllotmentAdmin(admin.ModelAdmin):
    list_display = ('patient_name', 'bed', 'allotment_date', 'discharge_date', 'is_active')
    list_filter = ('is_active', 'allotment_date', 'bed__ward')
    search_fields = ('patient_name', 'bed__bed_number', 'reason_for_admission')


@admin.register(Nurse)
class NurseAdmin(admin.ModelAdmin):
    list_display = (
        'employee_id',
        'full_name',
        'hospital',
        'assigned_ward',
        'shift',
        'status',
        'is_active',
    )
    list_filter = ('hospital', 'assigned_ward', 'shift', 'status', 'is_active')
    search_fields = ('employee_id', 'full_name', 'phone', 'email', 'specialization')


@admin.register(StaffMember)
class StaffMemberAdmin(admin.ModelAdmin):
    list_display = (
        'employee_id',
        'full_name',
        'department',
        'role_title',
        'hospital',
        'shift',
        'status',
        'is_active',
    )
    list_filter = ('department', 'hospital', 'assigned_ward', 'shift', 'status', 'is_active')
    search_fields = ('employee_id', 'full_name', 'department', 'role_title', 'phone', 'email')


    
