from django.contrib import admin
from django.utils.html import format_html
from .models import (
    TestCategory, LabTest, TestParameter, TestPackage,
    LabBooking, LabReport, ReportResult,
    CBCResult, RenalResult, LFTResult, LipidResult,
    SerologyResult, DengueResult, WidalResult,
    UPTResult, UrineResult, StoolResult, OtherTestResult,
    LabCart, LabCartItem,
)


# ===================== TEST CATALOG =====================

class TestParameterInline(admin.TabularInline):
    model = TestParameter
    extra = 3
    fields = ['name', 'unit', 'reference_male', 'reference_female', 'reference_general', 'order']


class LabTestInline(admin.TabularInline):
    model = LabTest
    extra = 1
    fields = ['name', 'price', 'price_max', 'sample_type', 'turnaround_time', 'is_active']


@admin.register(TestCategory)
class TestCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'order', 'is_active']
    list_filter = ['is_active']
    list_editable = ['order']
    inlines = [LabTestInline]


@admin.register(LabTest)
class LabTestAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'category', 'price', 'price_max', 'sample_type', 'is_active']
    list_filter = ['category', 'is_active', 'sample_type']
    search_fields = ['name', 'code', 'description']
    readonly_fields = ['code', 'created_at']
    inlines = [TestParameterInline]


# ===================== PACKAGES =====================

@admin.register(TestPackage)
class TestPackageAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'original_price', 'get_discount', 'get_test_count', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name']
    filter_horizontal = ['tests']
    readonly_fields = ['created_at']

    def get_discount(self, obj):
        return f"{obj.discount_percentage}%"
    get_discount.short_description = 'Discount'

    def get_test_count(self, obj):
        return obj.test_count
    get_test_count.short_description = 'Tests'


# ===================== CART =====================

class LabCartItemInline(admin.TabularInline):
    model = LabCartItem
    extra = 0


@admin.register(LabCart)
class LabCartAdmin(admin.ModelAdmin):
    list_display = ['user', 'item_count', 'total', 'updated_at']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [LabCartItemInline]

    def item_count(self, obj):
        return obj.item_count

    def total(self, obj):
        return obj.total


# ===================== BOOKING =====================

@admin.register(LabBooking)
class LabBookingAdmin(admin.ModelAdmin):
    list_display = [
        'booking_id', 'get_patient_name', 'get_patient_age', 'get_patient_gender',
        'booking_type', 'preferred_date', 'status',
        'total_amount', 'created_at',
    ]
    list_filter = ['status', 'booking_type', 'preferred_date']
    search_fields = ['booking_id', 'user__first_name', 'user__last_name', 'user__username']
    readonly_fields = ['booking_id', 'created_at', 'updated_at']
    filter_horizontal = ['tests']

    fieldsets = (
        ('Booking Info', {
            'fields': ('user', 'patient', 'booking_id', 'booking_type', 'status')
        }),
        ('Tests', {
            'fields': ('tests', 'package', 'total_amount')
        }),
        ('Schedule', {
            'fields': ('preferred_date', 'preferred_time', 'collection_address')
        }),
        ('Notes & Timestamps', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def get_patient_name(self, obj):
        return obj.patient_name
    get_patient_name.short_description = 'Patient'

    def get_patient_age(self, obj):
        return obj.patient_age
    get_patient_age.short_description = 'Age'

    def get_patient_gender(self, obj):
        return obj.patient_gender
    get_patient_gender.short_description = 'Gender'


# ===================== LAB REPORT with categorized inlines =====================

class CBCResultInline(admin.StackedInline):
    model = CBCResult
    extra = 0
    verbose_name = 'Complete Blood Cells (CBC)'
    verbose_name_plural = 'Complete Blood Cells (CBC)'
    fieldsets = (
        ('Hemoglobin', {'fields': (('hb', 'hb_reference'),)}),
        ('TLC', {'fields': (('tlc', 'tlc_reference'),)}),
        ('DLC (Differential Leukocyte Count)', {
            'fields': (
                ('neutrophils', 'neutrophils_reference'),
                ('lymphocytes', 'lymphocytes_reference'),
                ('monocytes', 'monocytes_reference'),
                ('eosinophils', 'eosinophils_reference'),
                ('basophils', 'basophils_reference'),
            )
        }),
        ('PCV & RBC', {
            'fields': (('pcv', 'pcv_reference'), ('rbc_count', 'rbc_count_reference'),)
        }),
        ('RBC Indices', {
            'fields': (('mcv', 'mcv_reference'), ('mch', 'mch_reference'), ('mchc', 'mchc_reference'),)
        }),
        ('Platelet & Coagulation', {
            'fields': (
                ('platelet_count', 'platelet_count_reference'),
                ('bt', 'bt_reference'), ('ct', 'ct_reference'), ('pt', 'pt_reference'),
            )
        }),
        ('ESR', {'fields': (('esr', 'esr_reference'),)}),
        ('Blood Sugar', {
            'fields': (
                ('blood_sugar_f', 'blood_sugar_f_reference'),
                ('blood_sugar_pp', 'blood_sugar_pp_reference'),
                ('blood_sugar_r', 'blood_sugar_r_reference'),
            )
        }),
        ('Serum Calcium', {'fields': (('serum_calcium', 'serum_calcium_reference'),)}),
    )


class RenalResultInline(admin.StackedInline):
    model = RenalResult
    extra = 0
    verbose_name = 'Renal Function Test'
    verbose_name_plural = 'RENAL FUNCTION TEST'
    fieldsets = (
        (None, {
            'fields': (
                ('uric_acid', 'uric_acid_reference'),
                ('blood_urea', 'blood_urea_reference'),
                ('ser_creatinine', 'ser_creatinine_reference'),
                ('na_plus', 'na_plus_reference'),
                ('k_plus', 'k_plus_reference'),
            )
        }),
    )


class LFTResultInline(admin.StackedInline):
    model = LFTResult
    extra = 0
    verbose_name = 'Liver Function Test (LFT)'
    verbose_name_plural = 'LIVER FUNCTION TEST (LFT)'
    fieldsets = (
        (None, {
            'fields': (
                ('total_serum_bilirubin', 'total_serum_bilirubin_reference'),
                ('direct_bilirubin', 'direct_bilirubin_reference'),
                ('indirect_bilirubin', 'indirect_bilirubin_reference'),
                ('sgot_ast', 'sgot_ast_reference'),
                ('sgpt_alt', 'sgpt_alt_reference'),
                ('alp', 'alp_reference'),
                ('serum_albumin', 'serum_albumin_reference'),
                ('total_protein', 'total_protein_reference'),
            )
        }),
    )


class LipidResultInline(admin.StackedInline):
    model = LipidResult
    extra = 0
    verbose_name = 'Lipid Profile'
    verbose_name_plural = 'LIPID PROFILE'
    fieldsets = (
        (None, {
            'fields': (
                ('total_cholesterol', 'total_cholesterol_reference'),
                ('hdl', 'hdl_reference'),
                ('triglycerides', 'triglycerides_reference'),
                ('ldl', 'ldl_reference'),
                ('vldl', 'vldl_reference'),
            )
        }),
    )


class SerologyResultInline(admin.StackedInline):
    model = SerologyResult
    extra = 0
    verbose_name = 'Serology'
    verbose_name_plural = 'SEROLOGY'
    fieldsets = (
        (None, {
            'fields': (
                'blood_grouping', 'vdrl', 'retro', 'hbsag', 'hcv', 'crp', 'ra_factor',
                ('aso_titre', 'aso_titre_reference'),
                'h_pylori', 'typhoid_igg_igm',
            )
        }),
    )


class DengueResultInline(admin.StackedInline):
    model = DengueResult
    extra = 0
    verbose_name = 'Dengue Test'
    verbose_name_plural = 'DENGUE TEST'
    fieldsets = ((None, {'fields': ('ns1', 'igm', 'igg')}),)


class WidalResultInline(admin.StackedInline):
    model = WidalResult
    extra = 0
    verbose_name = 'Widal Test'
    verbose_name_plural = 'WIDAL TEST'
    fieldsets = (
        (None, {
            'fields': (
                ('s_typhi_o', 's_typhi_o_reference'),
                ('s_typhi_h', 's_typhi_h_reference'),
                ('s_paratyphi_ah', 's_paratyphi_ah_reference'),
                ('s_paratyphi_bh', 's_paratyphi_bh_reference'),
            )
        }),
    )


class UPTResultInline(admin.StackedInline):
    model = UPTResult
    extra = 0
    verbose_name = 'UPT'
    verbose_name_plural = 'UPT (Urine Pregnancy Test)'


class UrineResultInline(admin.StackedInline):
    model = UrineResult
    extra = 0
    verbose_name = 'Urine R/E'
    verbose_name_plural = 'URINE R/E'
    fieldsets = (
        (None, {
            'fields': (
                'color', 'transparency', 'reaction',
                'sugar', 'albumin', 'phosphates',
                'pus_cells', 'rbc', 'epithelial_cells',
                'casts', 'ketone_bodies', 'mantoux',
            )
        }),
    )


class StoolResultInline(admin.StackedInline):
    model = StoolResult
    extra = 0
    verbose_name = 'Stool R/E'
    verbose_name_plural = 'STOOL R/E'
    fieldsets = (
        (None, {
            'fields': (
                'color', 'consistency', 'mucus', 'blood',
                'rbc', 'pus_cells', 'macrophages',
                'cyst_of_protozoa', 'ova_of_helminthes',
                'reducing_substances', 'occult_blood',
            )
        }),
    )


class OtherTestResultInline(admin.StackedInline):
    model = OtherTestResult
    extra = 0
    verbose_name = 'Other Tests'
    verbose_name_plural = 'OTHER TESTS (Sputum, MP)'
    fieldsets = (
        (None, {'fields': ('sputum_for_afb', 'mp_microscopy', 'mp_antigen')}),
    )


class ExtraResultInline(admin.TabularInline):
    model = ReportResult
    extra = 2
    verbose_name = 'Extra Investigation'
    verbose_name_plural = 'EXTRA INVESTIGATIONS (custom rows)'
    fields = ['section', 'investigation', 'result', 'unit', 'reference', 'flag', 'order']


@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    list_display = [
        'serial_number', 'get_patient_name', 'get_patient_age',
        'get_patient_gender', 'report_date',
        'referred_by', 'tested_by', 'status', 'created_at',
    ]
    list_filter = ['status', 'report_date']
    search_fields = [
        'serial_number', 'booking__user__first_name',
        'booking__user__last_name', 'booking__booking_id', 'referred_by',
    ]
    readonly_fields = ['created_at', 'updated_at', 'get_patient_info_display']
    save_on_top = True

    fieldsets = (
        ('Report Header (S.N. / MRN)', {
            'fields': ('booking', 'serial_number', 'report_date', 'patient_address', 'status')
        }),
        ('Patient Info (from Booking)', {
            'fields': ('get_patient_info_display',),
        }),
        ('Referring & Staff', {
            'fields': ('referred_by', 'tested_by', 'verified_by', 'signature')
        }),
        ('File Upload & Notes', {
            'fields': ('report_file', 'clinical_notes'),
            'classes': ('collapse',),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    inlines = [
        CBCResultInline,
        RenalResultInline,
        LFTResultInline,
        LipidResultInline,
        SerologyResultInline,
        DengueResultInline,
        WidalResultInline,
        UPTResultInline,
        UrineResultInline,
        StoolResultInline,
        OtherTestResultInline,
        ExtraResultInline,
    ]

    def get_patient_name(self, obj):
        return obj.booking.patient_name
    get_patient_name.short_description = 'Patient'

    def get_patient_age(self, obj):
        return obj.booking.patient_age
    get_patient_age.short_description = 'Age'

    def get_patient_gender(self, obj):
        return obj.booking.patient_gender
    get_patient_gender.short_description = 'Gender'

    def get_patient_info_display(self, obj):
        if not obj.pk:
            return 'Save first to see patient info'
        b = obj.booking
        return format_html(
            '<table style="border-collapse:collapse;">'
            '<tr><td><strong>Name:</strong></td><td style="padding-left:10px;">{}</td>'
            '<td style="padding-left:30px;"><strong>Date:</strong></td><td style="padding-left:10px;">{}</td></tr>'
            '<tr><td><strong>Age:</strong></td><td style="padding-left:10px;">{}</td>'
            '<td style="padding-left:30px;"><strong>Gender:</strong></td><td style="padding-left:10px;">{}</td></tr>'
            '<tr><td><strong>Phone:</strong></td><td style="padding-left:10px;">{}</td>'
            '<td style="padding-left:30px;"><strong>Booking ID:</strong></td><td style="padding-left:10px;">{}</td></tr>'
            '<tr><td><strong>Address:</strong></td><td style="padding-left:10px;" colspan="3">{}</td></tr>'
            '</table>',
            b.patient_name, obj.report_date,
            b.patient_age, b.patient_gender,
            b.patient_phone, b.booking_id,
            obj.patient_address or '-',
        )
    get_patient_info_display.short_description = 'Patient Details'


@admin.register(ReportResult)
class ReportResultAdmin(admin.ModelAdmin):
    list_display = ['get_patient', 'section', 'investigation', 'result', 'unit', 'reference', 'flag']
    list_filter = ['section', 'flag']
    search_fields = ['investigation', 'report__booking__user__first_name']
    list_editable = ['result', 'flag']
    list_per_page = 50

    def get_patient(self, obj):
        return obj.report.booking.patient_name
    get_patient.short_description = 'Patient'
