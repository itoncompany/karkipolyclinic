from django.db import models


class LabReport(models.Model):
    # Header Information
    patient_name = models.CharField(max_length=255)
    age = models.PositiveIntegerField()
    gender = models.CharField(max_length=10, choices=[(
        'Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')])
    address = models.CharField(max_length=255, blank=True, null=True)
    mrn_sn = models.CharField(max_length=50, verbose_name="S.N. / MRN")
    date = models.DateField()
    referred_by = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"{self.mrn_sn} - {self.patient_name}"


class CBCAndSugar(models.Model):
    report = models.OneToOneField(
        LabReport, on_delete=models.CASCADE, related_name='cbc_sugar')
    # Blood Sugar
    sugar_f = models.CharField(
        max_length=20, blank=True, verbose_name="Blood Sugar (Fasting)")
    sugar_pp = models.CharField(
        max_length=20, blank=True, verbose_name="Blood Sugar (PP / Non-Fasting)")
    sugar_r = models.CharField(
        max_length=20, blank=True, verbose_name="Blood Sugar (Random)")
    # CBC
    hb = models.CharField(max_length=20, blank=True, verbose_name="HB")
    tlc = models.CharField(max_length=20, blank=True, verbose_name="TLC")
    neutrophils = models.CharField(max_length=10, blank=True)
    lymphocytes = models.CharField(max_length=10, blank=True)
    monocytes = models.CharField(max_length=10, blank=True)
    eosinophils = models.CharField(max_length=10, blank=True)
    basophils = models.CharField(max_length=10, blank=True)
    pcv = models.CharField(max_length=20, blank=True)
    rbc_count = models.CharField(max_length=20, blank=True)
    platelet_count = models.CharField(max_length=20, blank=True)
    esr = models.CharField(max_length=20, blank=True)
    serum_calcium = models.CharField(max_length=20, blank=True)


class SerologyRecord(models.Model):
    report = models.OneToOneField(
        LabReport, on_delete=models.CASCADE, related_name='serology')
    # Blood Group & HIV
    blood_group = models.CharField(max_length=10, blank=True)
    retro_hiv = models.CharField(
        max_length=50, blank=True, verbose_name="Retro (HIV I&II)")
    hbsag = models.CharField(max_length=50, blank=True)
    hcv = models.CharField(max_length=50, blank=True)
    vdrl = models.CharField(max_length=50, blank=True)
    # Others
    crp = models.CharField(max_length=20, blank=True)
    ra_factor = models.CharField(max_length=20, blank=True)
    aso_titre = models.CharField(max_length=20, blank=True)
    typhoid = models.CharField(
        max_length=50, blank=True, verbose_name="Typhoid (IgG/IgM)")
    # Widal
    s_typhi_o = models.CharField(max_length=10, blank=True)
    s_typhi_h = models.CharField(max_length=10, blank=True)


class OrganFunction(models.Model):
    report = models.OneToOneField(
        LabReport, on_delete=models.CASCADE, related_name='organ_function')
    # RFT
    uric_acid = models.CharField(max_length=20, blank=True)
    blood_urea = models.CharField(max_length=20, blank=True)
    creatinine = models.CharField(max_length=20, blank=True)
    # LFT
    total_bilirubin = models.CharField(max_length=20, blank=True)
    sgot = models.CharField(max_length=20, blank=True, verbose_name="SGOT/AST")
    sgpt = models.CharField(max_length=20, blank=True, verbose_name="SGPT/ALT")
    # Lipid
    cholesterol = models.CharField(max_length=20, blank=True)
    triglycerides = models.CharField(max_length=20, blank=True)
    hdl = models.CharField(max_length=20, blank=True)
    ldl = models.CharField(max_length=20, blank=True)


class ExcretionRecord(models.Model):
    report = models.OneToOneField(
        LabReport, on_delete=models.CASCADE, related_name='excretion')
    # Urine
    u_sugar = models.CharField(max_length=50, blank=True)
    u_albumin = models.CharField(max_length=50, blank=True)
    u_pus = models.CharField(max_length=50, blank=True)
    # Stool
    s_protozoa = models.CharField(max_length=50, blank=True)
    s_helminths = models.CharField(max_length=50, blank=True)
