from django.contrib import admin
from django.contrib import messages
from Doctors.models import (
    Doctor, DoctorSpeciality, Education,
    Experience, TimeSlot, Blog,
)


# ===================== INLINES =====================

class DoctorSpecialityInline(admin.TabularInline):
    model = DoctorSpeciality
    extra = 1


class EducationInline(admin.TabularInline):
    model = Education
    extra = 1
    fields = ['institution', 'course', 'start_date', 'end_date', 'description', 'no_of_years']
    readonly_fields = ['no_of_years']


class ExperienceInline(admin.TabularInline):
    model = Experience
    extra = 1
    fields = [
        'title', 'hospital', 'start_date', 'end_date',
        'currently_working', 'employment', 'location',
        'job_description', 'year_of_experience',
    ]
    readonly_fields = ['year_of_experience']




# ===================== DOCTOR ADMIN =====================

@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):

    list_display = [
        'display_name',
        'user',
        'designation',
        'gender',
        'availability',
        'accepting_new_patients',
        'consultation_fee',
        'is_active',
        'created_at',
    ]

    list_filter = [
        'gender',
        'availability',
        'is_active',
        'accepting_new_patients',
        'created_at',
    ]

    search_fields = [
        'display_name',
        'user__username',
        'user__email',
        'designation',
        'address',
    ]

    readonly_fields = ['created_at', 'updated_at']

    date_hierarchy = 'created_at'

    autocomplete_fields = ['user']

    fieldsets = (
        ('Basic Info', {
            'fields': (
                'user',
                'display_name',
                'designation',
                'gender',
                'date_of_birth',
            ),
        }),
        ('Profile', {
            'fields': (
                'bio',
                'known_languages',
                'address',
            ),
        }),
        ('Settings', {
            'fields': (
                'availability',
                'accepting_new_patients',
                'consultation_fee',
                'is_active',
            ),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    inlines = [
        DoctorSpecialityInline,
        EducationInline,
        ExperienceInline,
     
     
    ]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change:
            messages.success(request, f"Doctor '{obj.display_name or obj.user.username}' has been updated successfully.")
        else:
            messages.success(request, f"Doctor '{obj.display_name or obj.user.username}' has been added successfully.")



# ===================== SPECIALITY ADMIN =====================

@admin.register(DoctorSpeciality)
class DoctorSpecialityAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'speciality', 'service', 'price']
    list_filter = ['speciality', 'service']
    search_fields = ['doctor__display_name', 'speciality', 'service']
    autocomplete_fields = ['doctor']


# ===================== TIMESLOT ADMIN =====================

@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ['doctor', 'day', 'start_time', 'end_time', 'is_available']
    list_filter = ['day', 'is_available']
    search_fields = ['doctor__display_name', 'doctor__user__username']


# ===================== BLOG ADMIN =====================

@admin.register(Blog)
class BlogAdmin(admin.ModelAdmin):
    list_display = ['title', 'doctor', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['title', 'doctor__display_name', 'doctor__user__username']
    list_editable = ['status']
    autocomplete_fields = ['doctor']