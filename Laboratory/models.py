from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from Patients.models import Patient
import random
import string


# ===================== TEST CATALOG =====================

class TestCategory(models.Model):
    CATEGORY_CHOICES = [
        ('cbc', 'Complete Blood Cells (CBC)'),
        ('renal', 'Renal Function Test'),
        ('lft', 'Liver Function Test (LFT)'),
        ('lipid', 'Lipid Profile'),
        ('serology', 'Serology'),
        ('dengue', 'Dengue Test'),
        ('widal', 'Widal Test'),
        ('urine', 'Urine R/E'),
        ('stool', 'Stool R/E'),
        ('hormone', 'Hormone & Endocrine Tests'),
        ('nutritional', 'Nutritional & Special Markers'),
        ('tumor', 'Tumor Markers & Advanced Tests'),
        ('coagulation', 'Coagulation & Hematology Advanced'),
        ('miscellaneous', 'Optional / Miscellaneous Tests'),
    ]

    name = models.CharField(max_length=100, choices=CATEGORY_CHOICES, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text='Font Awesome icon class e.g. fa-vial')
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.get_name_display()

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'Test Category'
        verbose_name_plural = 'Test Categories'


class LabTest(models.Model):
    category = models.ForeignKey(TestCategory, on_delete=models.CASCADE, related_name='tests')
    name = models.CharField(max_length=300)
    code = models.CharField(max_length=10, unique=True, editable=False)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text='Price in NPR')
    price_max = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text='Max price in NPR (for range pricing)'
    )
    sample_type = models.CharField(max_length=100, blank=True, help_text='e.g. Blood, Urine, Stool')
    turnaround_time = models.CharField(max_length=100, blank=True, help_text='e.g. 2-4 hours, 1 day')
    preparation = models.TextField(blank=True, help_text='Fasting instructions, etc.')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def generate_code(self):
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def clean(self):
        super().clean()
        if self.price_max is not None and self.price_max < self.price:
            raise ValidationError({'price_max': 'Maximum price must be greater than or equal to the base price.'})

    def save(self, *args, **kwargs):
        if not self.code:
            code = self.generate_code()
            while LabTest.objects.filter(code=code).exists():
                code = self.generate_code()
            self.code = code
        super().save(*args, **kwargs)

    @property
    def price_display(self):
        if self.price_max:
            return f"NPR {self.price} - {self.price_max}"
        return f"NPR {self.price}"

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['category', 'name']


class TestParameter(models.Model):
    test = models.ForeignKey(LabTest, on_delete=models.CASCADE, related_name='parameters')
    name = models.CharField(max_length=200)
    unit = models.CharField(max_length=50, blank=True, help_text='e.g. g/dl, mg/dL, mmol/L, %')
    reference_male = models.CharField(max_length=100, blank=True, help_text='Reference range for males')
    reference_female = models.CharField(max_length=100, blank=True, help_text='Reference range for females')
    reference_general = models.CharField(max_length=100, blank=True, help_text='General reference range (if same for M/F)')
    order = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.test.name} - {self.name}"

    class Meta:
        ordering = ['order', 'name']


# ===================== PACKAGES =====================

class TestPackage(models.Model):
    name = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    tests = models.ManyToManyField(LabTest, related_name='packages')
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text='Package price in NPR')
    original_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text='Original total if bought individually'
    )
    image = models.ImageField(upload_to='laboratory/packages/', blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def discount_percentage(self):
        if self.original_price and self.original_price > self.price:
            return int(((self.original_price - self.price) / self.original_price) * 100)
        return 0

    @property
    def test_count(self):
        return self.tests.count()

    def clean(self):
        super().clean()
        if self.original_price is not None and self.original_price < self.price:
            raise ValidationError({'original_price': 'Original price must be greater than or equal to the package price.'})

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


# ===================== BOOKING =====================

class LabBooking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('sample_collected', 'Sample Collected'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    BOOKING_TYPE_CHOICES = [
        ('walk_in', 'Walk-In'),
        ('home_collection', 'Home Collection'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lab_bookings')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='lab_bookings', null=True, blank=True)
    booking_id = models.CharField(max_length=12, unique=True, editable=False)
    tests = models.ManyToManyField(LabTest, related_name='bookings', blank=True)
    package = models.ForeignKey(TestPackage, on_delete=models.SET_NULL, null=True, blank=True, related_name='bookings')

    booking_type = models.CharField(max_length=20, choices=BOOKING_TYPE_CHOICES, default='walk_in')
    collection_address = models.TextField(blank=True, help_text='Required for home collection')
    preferred_date = models.DateField()
    preferred_time = models.TimeField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def generate_booking_id(self):
        prefix = 'LB'
        rand = ''.join(random.choices(string.digits, k=8))
        return f"{prefix}{rand}"

    def clean(self):
        super().clean()
        if self.booking_type == 'home_collection' and not (self.collection_address or '').strip():
            raise ValidationError({'collection_address': 'Collection address is required for home collection bookings.'})

    def save(self, *args, **kwargs):
        if not self.booking_id:
            bid = self.generate_booking_id()
            while LabBooking.objects.filter(booking_id=bid).exists():
                bid = self.generate_booking_id()
            self.booking_id = bid
        super().save(*args, **kwargs)

    @property
    def patient_name(self):
        if self.patient:
            return self.patient.user.get_full_name() or self.patient.user.username
        return self.user.get_full_name() or self.user.username

    @property
    def patient_age(self):
        return self.patient.age if self.patient else None

    @property
    def patient_gender(self):
        return self.patient.gender if self.patient else ''

    @property
    def patient_phone(self):
        source_user = self.patient.user if self.patient else self.user
        profile = getattr(source_user, 'profile', None)
        return getattr(profile, 'phone', '') if profile else ''

    def __str__(self):
        return f"{self.booking_id} - {self.patient_name}"

    class Meta:
        ordering = ['-created_at']


# ===================== LAB REPORT (matches real Nepali report) =====================

class LabReport(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('ready', 'Ready'),
        ('delivered', 'Delivered'),
    ]

    booking = models.OneToOneField(LabBooking, on_delete=models.CASCADE, related_name='report')

    serial_number = models.CharField(max_length=50, blank=True, verbose_name='S.N./ MRN')
    report_date = models.DateField()
    patient_address = models.CharField(max_length=300, blank=True)

    referred_by = models.CharField(max_length=200, blank=True, help_text='Referring doctor name')

    tested_by = models.CharField(max_length=200, blank=True)
    verified_by = models.CharField(max_length=200, blank=True)
    signature = models.ImageField(upload_to='laboratory/signatures/', blank=True)

    report_file = models.FileField(upload_to='laboratory/reports/', blank=True, help_text='Upload PDF report')

    clinical_notes = models.TextField(blank=True, help_text='*Please Correlate with Clinical Findings*')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Report #{self.serial_number} - {self.booking.patient_name}"

    class Meta:
        ordering = ['-created_at']


# ===================== EACH ROW = ONE RECORD (categorized) =====================

class CBCResult(models.Model):
    """Complete Blood Cells (CBC) - Left column of report"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='cbc')

    hb = models.CharField(max_length=50, blank=True, verbose_name='HB')
    hb_reference = models.CharField(max_length=100, default='M-13.5-17.5g/dl / F-12-16g/dl', editable=False)

    tlc = models.CharField(max_length=50, blank=True, verbose_name='TLC')
    tlc_reference = models.CharField(max_length=100, default='4000-11000/cu', editable=False)

    neutrophils = models.CharField(max_length=50, blank=True, verbose_name='Neutrophils')
    neutrophils_reference = models.CharField(max_length=100, default='40-70%', editable=False)

    lymphocytes = models.CharField(max_length=50, blank=True, verbose_name='Lymphocytes')
    lymphocytes_reference = models.CharField(max_length=100, default='25-35%', editable=False)

    monocytes = models.CharField(max_length=50, blank=True, verbose_name='Monocytes')
    monocytes_reference = models.CharField(max_length=100, default='2-10%', editable=False)

    eosinophils = models.CharField(max_length=50, blank=True, verbose_name='Eosinophils')
    eosinophils_reference = models.CharField(max_length=100, default='1-3%', editable=False)

    basophils = models.CharField(max_length=50, blank=True, verbose_name='Basophils')
    basophils_reference = models.CharField(max_length=100, default='0-1%', editable=False)

    pcv = models.CharField(max_length=50, blank=True, verbose_name='PCV')
    pcv_reference = models.CharField(max_length=100, default='M-38-54% / F-37-47%', editable=False)

    rbc_count = models.CharField(max_length=50, blank=True, verbose_name='RBC Count')
    rbc_count_reference = models.CharField(max_length=100, default='M:4.5-6.5 mil/cu / F:3.5-5.5 mil/cu', editable=False)

    mcv = models.CharField(max_length=50, blank=True, verbose_name='MCV')
    mcv_reference = models.CharField(max_length=100, default='76-96 fL', editable=False)

    mch = models.CharField(max_length=50, blank=True, verbose_name='MCH')
    mch_reference = models.CharField(max_length=100, default='26-34 pg', editable=False)

    mchc = models.CharField(max_length=50, blank=True, verbose_name='MCHC')
    mchc_reference = models.CharField(max_length=100, default='31-36%', editable=False)

    platelet_count = models.CharField(max_length=50, blank=True, verbose_name='Platelet Count')
    platelet_count_reference = models.CharField(max_length=100, default='1.5-4 Lakh/cu', editable=False)

    bt = models.CharField(max_length=50, blank=True, verbose_name='BT (Bleeding Time)')
    bt_reference = models.CharField(max_length=100, default='1-5 min', editable=False)

    ct = models.CharField(max_length=50, blank=True, verbose_name='CT (Clotting Time)')
    ct_reference = models.CharField(max_length=100, default='5-11 min', editable=False)

    pt = models.CharField(max_length=50, blank=True, verbose_name='PT (Prothrombin Time)')
    pt_reference = models.CharField(max_length=100, default='12 sec', editable=False)

    esr = models.CharField(max_length=50, blank=True, verbose_name='ESR')
    esr_reference = models.CharField(max_length=100, default='M: 0-10 mm/hr / F: 10-15 mm/hr', editable=False)

    blood_sugar_f = models.CharField(max_length=50, blank=True, verbose_name='Blood Sugar (F)')
    blood_sugar_f_reference = models.CharField(max_length=100, default='60-110 mg/dl', editable=False)

    blood_sugar_pp = models.CharField(max_length=50, blank=True, verbose_name='Blood Sugar (PP)')
    blood_sugar_pp_reference = models.CharField(max_length=100, default='<140 mg/dl', editable=False)

    blood_sugar_r = models.CharField(max_length=50, blank=True, verbose_name='Blood Sugar (R)')
    blood_sugar_r_reference = models.CharField(max_length=100, default='<140 mg/dl', editable=False)

    serum_calcium = models.CharField(max_length=50, blank=True, verbose_name='Serum Calcium')
    serum_calcium_reference = models.CharField(max_length=100, default='9-11 mEq', editable=False)

    def __str__(self):
        return f"CBC - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'CBC Result'
        verbose_name_plural = 'CBC Results'


class RenalResult(models.Model):
    """Renal Function Test"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='renal')

    uric_acid = models.CharField(max_length=50, blank=True, verbose_name='Uric Acid')
    uric_acid_reference = models.CharField(max_length=100, default='M: 3.5-7.2 mg/dL / F: 2.6-6.0 mg/dL', editable=False)

    blood_urea = models.CharField(max_length=50, blank=True, verbose_name='Blood Urea')
    blood_urea_reference = models.CharField(max_length=100, default='10-40 mg/dl', editable=False)

    ser_creatinine = models.CharField(max_length=50, blank=True, verbose_name='Ser. Creatinine')
    ser_creatinine_reference = models.CharField(max_length=100, default='0.6-1.30 mg/dl', editable=False)

    na_plus = models.CharField(max_length=50, blank=True, verbose_name='Na+')
    na_plus_reference = models.CharField(max_length=100, default='133-146 mmol/L', editable=False)

    k_plus = models.CharField(max_length=50, blank=True, verbose_name='K+')
    k_plus_reference = models.CharField(max_length=100, default='3.5-5.5 mmol/L', editable=False)

    def __str__(self):
        return f"Renal - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Renal Function Result'
        verbose_name_plural = 'Renal Function Results'


class LFTResult(models.Model):
    """Liver Function Test (LFT)"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='lft')

    total_serum_bilirubin = models.CharField(max_length=50, blank=True, verbose_name='Total Serum Bilirubin')
    total_serum_bilirubin_reference = models.CharField(max_length=100, default='<0.2 - 1.2 mg/dl', editable=False)

    direct_bilirubin = models.CharField(max_length=50, blank=True, verbose_name='Direct Bilirubin')
    direct_bilirubin_reference = models.CharField(max_length=100, default='<1.20 mg/dl', editable=False)

    indirect_bilirubin = models.CharField(max_length=50, blank=True, verbose_name='Indirect Bilirubin')
    indirect_bilirubin_reference = models.CharField(max_length=100, default='<0.30 mg/dl', editable=False)

    sgot_ast = models.CharField(max_length=50, blank=True, verbose_name='SGOT/AST')
    sgot_ast_reference = models.CharField(max_length=100, default='10-45 U/L', editable=False)

    sgpt_alt = models.CharField(max_length=50, blank=True, verbose_name='SGPT/ALT')
    sgpt_alt_reference = models.CharField(max_length=100, default='10-50 U/L', editable=False)

    alp = models.CharField(max_length=50, blank=True, verbose_name='ALP')
    alp_reference = models.CharField(max_length=100, default='40-125 U/L', editable=False)

    serum_albumin = models.CharField(max_length=50, blank=True, verbose_name='Serum Albumin')
    serum_albumin_reference = models.CharField(max_length=100, default='3.5-5.0 g/dL', editable=False)

    total_protein = models.CharField(max_length=50, blank=True, verbose_name='Total Protein')
    total_protein_reference = models.CharField(max_length=100, default='6.6-8.7 g/dL', editable=False)

    def __str__(self):
        return f"LFT - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'LFT Result'
        verbose_name_plural = 'LFT Results'


class LipidResult(models.Model):
    """Lipid Profile"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='lipid')

    total_cholesterol = models.CharField(max_length=50, blank=True, verbose_name='Total Cholesterol')
    total_cholesterol_reference = models.CharField(max_length=100, default='<200 mg/dL', editable=False)

    hdl = models.CharField(max_length=50, blank=True, verbose_name='HDL')
    hdl_reference = models.CharField(max_length=100, default='30-65 mg/dL', editable=False)

    triglycerides = models.CharField(max_length=50, blank=True, verbose_name='Triglycerides')
    triglycerides_reference = models.CharField(max_length=100, default='<200 mg/dL', editable=False)

    ldl = models.CharField(max_length=50, blank=True, verbose_name='LDL')
    ldl_reference = models.CharField(max_length=100, default='<130 mg/dL', editable=False)

    vldl = models.CharField(max_length=50, blank=True, verbose_name='VLDL')
    vldl_reference = models.CharField(max_length=100, default='5-35 mg/dL', editable=False)

    ldl_note = models.CharField(
        max_length=200, blank=True, editable=False,
        default='LDL-Optimal<100 Near optimal 100-130 Borderline 130-159 High 160-189 Very high >190'
    )

    def __str__(self):
        return f"Lipid - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Lipid Profile Result'
        verbose_name_plural = 'Lipid Profile Results'


class SerologyResult(models.Model):
    """Serology"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='serology')

    blood_grouping = models.CharField(max_length=50, blank=True, verbose_name='Blood Grouping')
    vdrl = models.CharField(max_length=50, blank=True, verbose_name='VDRL')
    retro = models.CharField(max_length=50, blank=True, verbose_name='Retro')
    hbsag = models.CharField(max_length=50, blank=True, verbose_name='HBsAg')
    hcv = models.CharField(max_length=50, blank=True, verbose_name='HCV')
    crp = models.CharField(max_length=50, blank=True, verbose_name='CRP')
    ra_factor = models.CharField(max_length=50, blank=True, verbose_name='RA Factor')

    aso_titre = models.CharField(max_length=50, blank=True, verbose_name='ASO Titre')
    aso_titre_reference = models.CharField(max_length=100, default='<200', editable=False)

    h_pylori = models.CharField(max_length=50, blank=True, verbose_name='H. Pylori')
    typhoid_igg_igm = models.CharField(max_length=50, blank=True, verbose_name='Typhoid (IgG/IgM)')

    def __str__(self):
        return f"Serology - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Serology Result'
        verbose_name_plural = 'Serology Results'


class DengueResult(models.Model):
    """Dengue Test"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='dengue')

    ns1 = models.CharField(max_length=50, blank=True, verbose_name='NS1')
    igm = models.CharField(max_length=50, blank=True, verbose_name='IgM')
    igg = models.CharField(max_length=50, blank=True, verbose_name='IgG')

    def __str__(self):
        return f"Dengue - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Dengue Result'
        verbose_name_plural = 'Dengue Results'


class WidalResult(models.Model):
    """Widal Test"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='widal')

    s_typhi_o = models.CharField(max_length=50, blank=True, verbose_name='S. typhi (O)')
    s_typhi_o_reference = models.CharField(max_length=100, default='<1:80', editable=False)

    s_typhi_h = models.CharField(max_length=50, blank=True, verbose_name='S. typhi (H)')
    s_typhi_h_reference = models.CharField(max_length=100, default='<1:80', editable=False)

    s_paratyphi_ah = models.CharField(max_length=50, blank=True, verbose_name='S. paratyphi (AH)')
    s_paratyphi_ah_reference = models.CharField(max_length=100, default='<1:80', editable=False)

    s_paratyphi_bh = models.CharField(max_length=50, blank=True, verbose_name='S. paratyphi (BH)')
    s_paratyphi_bh_reference = models.CharField(max_length=100, default='<1:80', editable=False)

    def __str__(self):
        return f"Widal - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Widal Result'
        verbose_name_plural = 'Widal Results'


class UPTResult(models.Model):
    """Urine Pregnancy Test"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='upt')

    upt = models.CharField(max_length=50, blank=True, verbose_name='UPT')

    def __str__(self):
        return f"UPT - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'UPT Result'
        verbose_name_plural = 'UPT Results'


class UrineResult(models.Model):
    """Urine R/E"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='urine')

    color = models.CharField(max_length=50, blank=True, verbose_name='Color')
    transparency = models.CharField(max_length=50, blank=True, verbose_name='Transparency')
    reaction = models.CharField(max_length=50, blank=True, verbose_name='Reaction')
    sugar = models.CharField(max_length=50, blank=True, verbose_name='Sugar')
    albumin = models.CharField(max_length=50, blank=True, verbose_name='Albumin')
    phosphates = models.CharField(max_length=50, blank=True, verbose_name='Phosphates')
    pus_cells = models.CharField(max_length=50, blank=True, verbose_name='Pus Cells')
    rbc = models.CharField(max_length=50, blank=True, verbose_name='RBC')
    epithelial_cells = models.CharField(max_length=50, blank=True, verbose_name='Epithelial Cells')
    casts = models.CharField(max_length=50, blank=True, verbose_name='Casts')
    ketone_bodies = models.CharField(max_length=50, blank=True, verbose_name='Ketone Bodies')
    mantoux = models.CharField(max_length=50, blank=True, verbose_name='Mantoux')

    def __str__(self):
        return f"Urine R/E - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Urine R/E Result'
        verbose_name_plural = 'Urine R/E Results'


class StoolResult(models.Model):
    """Stool R/E"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='stool')

    color = models.CharField(max_length=50, blank=True, verbose_name='Color')
    consistency = models.CharField(max_length=50, blank=True, verbose_name='Consistency')
    mucus = models.CharField(max_length=50, blank=True, verbose_name='Mucus')
    blood = models.CharField(max_length=50, blank=True, verbose_name='Blood')
    rbc = models.CharField(max_length=50, blank=True, verbose_name='RBC')
    pus_cells = models.CharField(max_length=50, blank=True, verbose_name='Pus Cells')
    macrophages = models.CharField(max_length=50, blank=True, verbose_name='Macrophages')
    cyst_of_protozoa = models.CharField(max_length=50, blank=True, verbose_name='Cyst of Protozoa')
    ova_of_helminthes = models.CharField(max_length=50, blank=True, verbose_name='Ova of Helminthes')
    reducing_substances = models.CharField(max_length=50, blank=True, verbose_name='Reducing Substances')
    occult_blood = models.CharField(max_length=50, blank=True, verbose_name='Occult Blood')

    def __str__(self):
        return f"Stool R/E - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Stool R/E Result'
        verbose_name_plural = 'Stool R/E Results'


class OtherTestResult(models.Model):
    """Sputum for AFB, MP Microscopy, MP Antigen"""
    report = models.OneToOneField(LabReport, on_delete=models.CASCADE, related_name='other_tests')

    sputum_for_afb = models.CharField(max_length=100, blank=True, verbose_name='Sputum for AFB')
    mp_microscopy = models.CharField(max_length=100, blank=True, verbose_name='MP Microscopy')
    mp_antigen = models.CharField(max_length=100, blank=True, verbose_name='MP Antigen')

    def __str__(self):
        return f"Other Tests - {self.report.booking.patient_name}"

    class Meta:
        verbose_name = 'Other Test Result'
        verbose_name_plural = 'Other Test Results'


# ===================== LAB CART =====================

class LabCart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='lab_cart')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total(self):
        return sum(item.price for item in self.items.all())

    @property
    def item_count(self):
        return self.items.count()

    def __str__(self):
        return f"Lab Cart - {self.user.username}"


class LabCartItem(models.Model):
    cart = models.ForeignKey(LabCart, on_delete=models.CASCADE, related_name='items')
    test = models.ForeignKey(LabTest, on_delete=models.CASCADE, null=True, blank=True)
    package = models.ForeignKey(TestPackage, on_delete=models.CASCADE, null=True, blank=True)

    def clean(self):
        super().clean()
        if bool(self.test) == bool(self.package):
            raise ValidationError('Select exactly one item source: either a test or a package.')

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def price(self):
        if self.package:
            return self.package.price
        elif self.test:
            return self.test.price
        return 0

    @property
    def name(self):
        if self.package:
            return self.package.name
        elif self.test:
            return self.test.name
        return ''

    @property
    def item_type(self):
        return 'package' if self.package else 'test'

    def __str__(self):
        return f"{self.name}"

    class Meta:
        unique_together = [('cart', 'test'), ('cart', 'package')]


class ReportResult(models.Model):
    """Extra custom investigation rows (beyond the standard form)"""
    SECTION_CHOICES = [
        ('cbc', 'Complete Blood Cells (CBC)'),
        ('renal', 'Renal Function Test'),
        ('lft', 'Liver Function Test (LFT)'),
        ('lipid', 'Lipid Profile'),
        ('serology', 'Serology'),
        ('dengue', 'Dengue Test'),
        ('widal', 'Widal Test'),
        ('urine', 'Urine R/E'),
        ('stool', 'Stool R/E'),
        ('upt', 'UPT'),
        ('sputum', 'Sputum for AFB'),
        ('mp', 'MP (Malaria)'),
        ('other', 'Other'),
    ]

    FLAG_CHOICES = [
        ('normal', 'Normal'),
        ('low', 'Low'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]

    report = models.ForeignKey(LabReport, on_delete=models.CASCADE, related_name='extra_results')
    section = models.CharField(max_length=20, choices=SECTION_CHOICES)
    parameter = models.ForeignKey(TestParameter, on_delete=models.SET_NULL, null=True, blank=True)
    investigation = models.CharField(max_length=200, help_text='Test/Investigation name')
    result = models.CharField(max_length=200, blank=True)
    unit = models.CharField(max_length=50, blank=True)
    reference = models.CharField(max_length=200, blank=True, help_text='Normal reference range')
    flag = models.CharField(max_length=10, choices=FLAG_CHOICES, default='normal')
    order = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.investigation}: {self.result}"

    class Meta:
        ordering = ['section', 'order']
        verbose_name = 'Extra Result'
        verbose_name_plural = 'Extra Results'
