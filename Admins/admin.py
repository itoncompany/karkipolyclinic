from django.contrib import admin
from .models import *

class CBCInline(admin.StackedInline):
    model = CBCAndSugar
    fieldsets = [
        ('Sugar (Fasting/Non-Fasting)', {'fields': [('sugar_f', 'sugar_pp', 'sugar_r')]}),
        ('CBC Details', {'fields': [('hb', 'tlc'), ('neutrophils', 'lymphocytes', 'monocytes'), ('pcv', 'rbc_count', 'platelet_count')]}),
    ]

class SerologyInline(admin.StackedInline):
    model = SerologyRecord
    fieldsets = [
        ('Blood Group & HIV', {'fields': [('blood_group', 'retro_hiv')]}),
        ('Tests', {'fields': [('hbsag', 'hcv', 'vdrl'), ('crp', 'ra_factor', 'aso_titre')]}),
    ]

class OrganInline(admin.StackedInline):
    model = OrganFunction

class ExcretionInline(admin.StackedInline):
    model = ExcretionRecord

@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    list_display = ('mrn_sn', 'patient_name', 'date')
    search_fields = ('patient_name', 'mrn_sn')
    inlines = [CBCInline, SerologyInline, OrganInline, ExcretionInline]