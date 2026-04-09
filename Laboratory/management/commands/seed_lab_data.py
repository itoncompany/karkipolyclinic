from django.core.management.base import BaseCommand
from Laboratory.models import TestCategory, LabTest, TestParameter


class Command(BaseCommand):
    help = 'Seed all laboratory test categories, tests, and parameters with reference ranges'

    def handle(self, *args, **options):

        # ==================== CATEGORIES ====================
        categories_data = [
            ('cbc', 1),
            ('renal', 2),
            ('lft', 3),
            ('lipid', 4),
            ('serology', 5),
            ('dengue', 6),
            ('widal', 7),
            ('urine', 8),
            ('stool', 9),
            ('hormone', 10),
            ('nutritional', 11),
            ('tumor', 12),
            ('coagulation', 13),
            ('miscellaneous', 14),
        ]

        cats = {}
        for name, order in categories_data:
            cat, _ = TestCategory.objects.get_or_create(
                name=name, defaults={'order': order, 'is_active': True}
            )
            cats[name] = cat

        self.stdout.write(self.style.SUCCESS(f'Created {len(cats)} categories'))

        # ==================== TESTS & PARAMETERS ====================
        # Format: (category_key, test_name, price, sample_type, parameters_list)
        # parameters: (name, unit, ref_male, ref_female, ref_general, order)

        tests_data = [

            # ───────── CBC ─────────
            ('cbc', 'Complete Blood Count (CBC)', 400, 'Blood', [
                ('HB (Hemoglobin)', 'g/dl', '13.5-17.5', '12-16', '', 1),
                ('TLC (Total Leukocyte Count)', '/cu mm', '', '', '4000-11000', 2),
                ('Neutrophils', '%', '', '', '40-70', 3),
                ('Lymphocytes', '%', '', '', '25-35', 4),
                ('Monocytes', '%', '', '', '2-10', 5),
                ('Eosinophils', '%', '', '', '1-3', 6),
                ('Basophils', '%', '', '', '0-1', 7),
                ('PCV (Packed Cell Volume)', '%', '38-54', '37-47', '', 8),
                ('RBC Count', 'mil/cu mm', '4.5-6.5', '3.5-5.5', '', 9),
                ('MCV', 'fL', '', '', '76-96', 10),
                ('MCH', 'pg', '', '', '26-34', 11),
                ('MCHC', '%', '', '', '31-36', 12),
                ('Platelet Count', 'Lakh/cu mm', '', '', '1.5-4', 13),
                ('BT (Bleeding Time)', 'min', '', '', '1-5', 14),
                ('CT (Clotting Time)', 'min', '', '', '5-11', 15),
                ('PT (Prothrombin Time)', 'sec', '', '', '12', 16),
                ('ESR', 'mm/hr', '0-10', '10-15', '', 17),
            ]),

            ('cbc', 'Blood Sugar (Fasting)', 100, 'Blood', [
                ('Blood Sugar (F)', 'mg/dl', '', '', '60-110', 1),
            ]),

            ('cbc', 'Blood Sugar (PP)', 100, 'Blood', [
                ('Blood Sugar (PP)', 'mg/dl', '', '', '<140', 1),
            ]),

            ('cbc', 'Blood Sugar (Random)', 100, 'Blood', [
                ('Blood Sugar (R)', 'mg/dl', '', '', '<140', 1),
            ]),

            ('cbc', 'Serum Calcium', 400, 'Blood', [
                ('Serum Calcium', 'mEq', '', '', '9-11', 1),
            ]),

            # ───────── RENAL FUNCTION TEST ─────────
            ('renal', 'Renal Function Test (RFT)', 800, 'Blood', [
                ('Uric Acid', 'mg/dL', '3.5-7.2', '2.6-6.0', '', 1),
                ('Blood Urea', 'mg/dl', '', '', '10-40', 2),
                ('Ser. Creatinine', 'mg/dl', '', '', '0.6-1.30', 3),
                ('Na+ (Sodium)', 'mmol/L', '', '', '133-146', 4),
                ('K+ (Potassium)', 'mmol/L', '', '', '3.5-5.5', 5),
            ]),

            # ───────── LIVER FUNCTION TEST ─────────
            ('lft', 'Liver Function Test (LFT)', 1000, 'Blood', [
                ('Total Serum Bilirubin', 'mg/dl', '', '', '0.2-1.2', 1),
                ('Direct Bilirubin', 'mg/dl', '', '', '<1.20', 2),
                ('Indirect Bilirubin', 'mg/dl', '', '', '<0.30', 3),
                ('SGOT / AST', 'U/L', '', '', '10-45', 4),
                ('SGPT / ALT', 'U/L', '', '', '10-50', 5),
                ('ALP (Alkaline Phosphatase)', 'U/L', '', '', '40-125', 6),
                ('Serum Albumin', 'g/dL', '', '', '3.5-5.0', 7),
                ('Total Protein', 'g/dL', '', '', '6.6-8.7', 8),
            ]),

            # ───────── LIPID PROFILE ─────────
            ('lipid', 'Lipid Profile', 800, 'Blood', [
                ('Total Cholesterol', 'mg/dL', '', '', '<200', 1),
                ('HDL (High Density Lipoprotein)', 'mg/dL', '', '', '30-65', 2),
                ('Triglycerides', 'mg/dL', '', '', '<200', 3),
                ('LDL (Low Density Lipoprotein)', 'mg/dL', '', '', '<130', 4),
                ('VLDL', 'mg/dL', '', '', '5-35', 5),
            ]),

            # ───────── SEROLOGY ─────────
            ('serology', 'Blood Grouping', 100, 'Blood', [
                ('Blood Group', '', '', '', 'A/B/AB/O', 1),
                ('Rh Factor', '', '', '', 'Positive/Negative', 2),
            ]),

            ('serology', 'VDRL', 300, 'Blood', [
                ('VDRL', '', '', '', 'Non-Reactive', 1),
            ]),

            ('serology', 'Retro (HIV)', 450, 'Blood', [
                ('Retro (HIV I & II)', '', '', '', 'Non-Reactive', 1),
            ]),

            ('serology', 'HBsAg (Hepatitis B)', 500, 'Blood', [
                ('HBsAg', '', '', '', 'Non-Reactive', 1),
            ]),

            ('serology', 'HCV (Hepatitis C)', 800, 'Blood', [
                ('HCV Antibody', '', '', '', 'Non-Reactive', 1),
            ]),

            ('serology', 'CRP (C-Reactive Protein)', 900, 'Blood', [
                ('CRP (Quantitative)', 'mg/L', '', '', '<6', 1),
            ]),

            ('serology', 'RA Factor', 600, 'Blood', [
                ('RA Factor', 'IU/mL', '', '', '<14', 1),
            ]),

            ('serology', 'ASO Titre', 500, 'Blood', [
                ('ASO Titre', 'IU/mL', '', '', '<200', 1),
            ]),

            ('serology', 'H. Pylori', 800, 'Blood', [
                ('H. Pylori IgG', '', '', '', 'Negative', 1),
            ]),

            ('serology', 'Typhoid (IgG/IgM)', 800, 'Blood', [
                ('Typhoid IgG', '', '', '', 'Negative', 1),
                ('Typhoid IgM', '', '', '', 'Negative', 2),
            ]),

            # ───────── DENGUE TEST ─────────
            ('dengue', 'Dengue Test', 1200, 'Blood', [
                ('NS1 Antigen', '', '', '', 'Negative', 1),
                ('Dengue IgM', '', '', '', 'Negative', 2),
                ('Dengue IgG', '', '', '', 'Negative', 3),
            ]),

            # ───────── WIDAL TEST ─────────
            ('widal', 'Widal Test', 400, 'Blood', [
                ('S. typhi (O)', '', '', '', '<1:80', 1),
                ('S. typhi (H)', '', '', '', '<1:80', 2),
                ('S. paratyphi (AH)', '', '', '', '<1:80', 3),
                ('S. paratyphi (BH)', '', '', '', '<1:80', 4),
            ]),

            # ───────── URINE R/E ─────────
            ('urine', 'Routine Urinalysis (Urine R/E)', 80, 'Urine', [
                ('Color', '', '', '', 'Pale Yellow', 1),
                ('Transparency', '', '', '', 'Clear', 2),
                ('Reaction (pH)', '', '', '', '4.5-8.0', 3),
                ('Sugar', '', '', '', 'Nil', 4),
                ('Albumin', '', '', '', 'Nil', 5),
                ('Phosphates', '', '', '', 'Nil', 6),
                ('Pus Cells', '/HPF', '', '', '0-5', 7),
                ('RBC', '/HPF', '', '', '0-2', 8),
                ('Epithelial Cells', '/HPF', '', '', 'Few', 9),
                ('Casts', '', '', '', 'Nil', 10),
                ('Ketone Bodies', '', '', '', 'Nil', 11),
                ('Mantoux', '', '', '', 'Negative', 12),
            ]),

            ('urine', 'UPT (Urine Pregnancy Test)', 200, 'Urine', [
                ('UPT', '', '', '', 'Positive/Negative', 1),
            ]),

            # ───────── STOOL R/E ─────────
            ('stool', 'Stool Routine Examination (Stool R/E)', 80, 'Stool', [
                ('Color', '', '', '', 'Brown', 1),
                ('Consistency', '', '', '', 'Formed', 2),
                ('Mucus', '', '', '', 'Absent', 3),
                ('Blood', '', '', '', 'Absent', 4),
                ('RBC', '/HPF', '', '', 'Nil', 5),
                ('Pus Cells', '/HPF', '', '', 'Nil', 6),
                ('Macrophages', '', '', '', 'Nil', 7),
                ('Cyst of Protozoa', '', '', '', 'Not Seen', 8),
                ('Ova of Helminthes', '', '', '', 'Not Seen', 9),
                ('Reducing Substances', '', '', '', 'Nil', 10),
                ('Occult Blood', '', '', '', 'Negative', 11),
            ]),

            # ───────── SPUTUM / MALARIA ─────────
            ('miscellaneous', 'Sputum for AFB', 300, 'Sputum', [
                ('Sputum for AFB', '', '', '', 'Not Detected', 1),
            ]),

            ('miscellaneous', 'MP Microscopy (Malaria)', 200, 'Blood', [
                ('MP Microscopy', '', '', '', 'No Parasite Seen', 1),
            ]),

            ('miscellaneous', 'MP Antigen (Malaria Rapid)', 400, 'Blood', [
                ('MP Antigen', '', '', '', 'Negative', 1),
            ]),

            # ───────── HORMONE & ENDOCRINE ─────────
            ('hormone', 'Thyroid Function Test (TFT)', 1200, 'Blood', [
                ('T3 (Triiodothyronine)', 'ng/dL', '', '', '80-200', 1),
                ('T4 (Thyroxine)', 'ug/dL', '', '', '4.5-12.5', 2),
                ('TSH', 'mIU/L', '', '', '0.4-4.0', 3),
            ]),

            ('hormone', 'Free T3', 400, 'Blood', [
                ('Free T3', 'pg/mL', '', '', '2.0-4.4', 1),
            ]),

            ('hormone', 'Free T4', 400, 'Blood', [
                ('Free T4', 'ng/dL', '', '', '0.8-1.8', 1),
            ]),

            ('hormone', 'TSH (CLIA)', 350, 'Blood', [
                ('TSH (CLIA)', 'mIU/L', '', '', '0.4-4.0', 1),
            ]),

            ('hormone', 'Cortisol', 1400, 'Blood', [
                ('Cortisol (Morning)', 'ug/dL', '', '', '5-25', 1),
                ('Cortisol (Evening)', 'ug/dL', '', '', '2.5-12.5', 2),
            ]),

            ('hormone', 'FSH', 1200, 'Blood', [
                ('FSH', 'mIU/mL', '1.5-12.4', '3.5-12.5', '', 1),
            ]),

            ('hormone', 'LH', 1200, 'Blood', [
                ('LH', 'mIU/mL', '1.7-8.6', '2.4-12.6', '', 1),
            ]),

            ('hormone', 'Prolactin', 1200, 'Blood', [
                ('Prolactin', 'ng/mL', '4.0-15.2', '4.8-23.3', '', 1),
            ]),

            ('hormone', 'Progesterone', 1200, 'Blood', [
                ('Progesterone', 'ng/mL', '0.2-1.4', '0.2-25.0', '', 1),
            ]),

            ('hormone', 'Testosterone', 1500, 'Blood', [
                ('Testosterone', 'ng/dL', '270-1070', '15-70', '', 1),
            ]),

            ('hormone', 'HbA1c (Glycated Hemoglobin)', 600, 'Blood', [
                ('HbA1c', '%', '', '', '<5.7 Normal / 5.7-6.4 Pre-diabetic / >6.5 Diabetic', 1),
            ]),

            ('hormone', 'Insulin (Fasting)', 1400, 'Blood', [
                ('Insulin (Fasting)', 'uIU/mL', '', '', '2.6-24.9', 1),
            ]),

            # ───────── NUTRITIONAL & SPECIAL MARKERS ─────────
            ('nutritional', 'Vitamin D', 2200, 'Blood', [
                ('Vitamin D (25-OH)', 'ng/mL', '', '', '30-100 Sufficient / 20-29 Insufficient / <20 Deficient', 1),
            ]),

            ('nutritional', 'Vitamin B12', 1200, 'Blood', [
                ('Vitamin B12', 'pg/mL', '', '', '200-900', 1),
            ]),

            ('nutritional', 'Iron Profile', 1800, 'Blood', [
                ('Serum Iron', 'ug/dL', '60-170', '37-145', '', 1),
                ('TIBC', 'ug/dL', '', '', '250-370', 2),
                ('Transferrin Saturation', '%', '', '', '20-50', 3),
            ]),

            ('nutritional', 'Ferritin', 1500, 'Blood', [
                ('Ferritin', 'ng/mL', '20-250', '10-120', '', 1),
            ]),

            ('nutritional', 'Folate / Folic Acid', 1500, 'Blood', [
                ('Folate', 'ng/mL', '', '', '3.0-17.0', 1),
            ]),

            # ───────── TUMOR MARKERS ─────────
            ('tumor', 'CA-125 (Ovarian)', 1400, 'Blood', [
                ('CA-125', 'U/mL', '', '', '<35', 1),
            ]),

            ('tumor', 'CEA (Carcinoembryonic)', 1400, 'Blood', [
                ('CEA', 'ng/mL', '', '', '<5.0 (Non-smoker) / <10.0 (Smoker)', 1),
            ]),

            ('tumor', 'CA 15-3 (Breast)', 2000, 'Blood', [
                ('CA 15-3', 'U/mL', '', '', '<31.3', 1),
            ]),

            ('tumor', 'CA 19-9 (Pancreatic)', 2000, 'Blood', [
                ('CA 19-9', 'U/mL', '', '', '<37', 1),
            ]),

            ('tumor', 'AFP (Alpha-fetoprotein)', 1400, 'Blood', [
                ('AFP', 'ng/mL', '', '', '<10', 1),
            ]),

            ('tumor', 'PSA (Prostate)', 1400, 'Blood', [
                ('PSA (Total)', 'ng/mL', '<4.0', '', '', 1),
            ]),

            ('tumor', 'TORCH Panel', 4000, 'Blood', [
                ('Toxoplasma IgG', '', '', '', 'Negative', 1),
                ('Toxoplasma IgM', '', '', '', 'Negative', 2),
                ('Rubella IgG', '', '', '', 'Negative', 3),
                ('Rubella IgM', '', '', '', 'Negative', 4),
                ('CMV IgG', '', '', '', 'Negative', 5),
                ('CMV IgM', '', '', '', 'Negative', 6),
                ('HSV IgG', '', '', '', 'Negative', 7),
                ('HSV IgM', '', '', '', 'Negative', 8),
            ]),

            # ───────── COAGULATION ─────────
            ('coagulation', 'APTT / APPT Test', 450, 'Blood', [
                ('APTT', 'sec', '', '', '25-35', 1),
            ]),

            ('coagulation', 'Clotting Time', 80, 'Blood', [
                ('Clotting Time', 'min', '', '', '5-11', 1),
            ]),

            ('coagulation', 'Blood Culture', 350, 'Blood', [
                ('Blood Culture', '', '', '', 'No Growth', 1),
            ]),

            ('coagulation', 'D-Dimer', 1500, 'Blood', [
                ('D-Dimer', 'ng/mL', '', '', '<500', 1),
            ]),

            # ───────── MISCELLANEOUS ─────────
            ('miscellaneous', 'Electrolytes Panel', 450, 'Blood', [
                ('Na+ (Sodium)', 'mmol/L', '', '', '133-146', 1),
                ('K+ (Potassium)', 'mmol/L', '', '', '3.5-5.5', 2),
                ('Cl- (Chloride)', 'mmol/L', '', '', '98-106', 3),
            ]),

            ('miscellaneous', 'Lipase', 700, 'Blood', [
                ('Lipase', 'U/L', '', '', '0-160', 1),
            ]),

            ('miscellaneous', 'Amylase', 650, 'Blood', [
                ('Amylase', 'U/L', '', '', '28-100', 1),
            ]),

            ('miscellaneous', 'IGRA (TB Immune Test)', 4800, 'Blood', [
                ('IGRA / QuantiFERON', '', '', '', 'Negative', 1),
            ]),

            ('miscellaneous', 'Urine Culture & Sensitivity', 400, 'Urine', [
                ('Urine Culture', '', '', '', 'No Growth / Organism Identified', 1),
            ]),

            ('miscellaneous', '24-Hour Urine Protein', 600, 'Urine', [
                ('24-Hour Urine Protein', 'mg/24hr', '', '', '<150', 1),
            ]),

            ('miscellaneous', 'Stool Culture', 400, 'Stool', [
                ('Stool Culture', '', '', '', 'No Growth / Organism Identified', 1),
            ]),

            ('miscellaneous', 'Brucella IgG/IgM', 1400, 'Blood', [
                ('Brucella IgG', '', '', '', 'Negative', 1),
                ('Brucella IgM', '', '', '', 'Negative', 2),
            ]),

            ('miscellaneous', 'Toxoplasma IgG/IgM', 800, 'Blood', [
                ('Toxoplasma IgG', '', '', '', 'Negative', 1),
                ('Toxoplasma IgM', '', '', '', 'Negative', 2),
            ]),
        ]

        test_count = 0
        param_count = 0

        for cat_key, test_name, price, sample_type, params in tests_data:
            category = cats[cat_key]
            test, created = LabTest.objects.get_or_create(
                name=test_name,
                category=category,
                defaults={
                    'price': price,
                    'sample_type': sample_type,
                    'is_active': True,
                }
            )
            if created:
                test_count += 1

            for p_name, p_unit, p_ref_m, p_ref_f, p_ref_g, p_order in params:
                _, p_created = TestParameter.objects.get_or_create(
                    test=test,
                    name=p_name,
                    defaults={
                        'unit': p_unit,
                        'reference_male': p_ref_m,
                        'reference_female': p_ref_f,
                        'reference_general': p_ref_g,
                        'order': p_order,
                    }
                )
                if p_created:
                    param_count += 1

        self.stdout.write(self.style.SUCCESS(
            f'Done! Created {test_count} tests and {param_count} parameters across {len(cats)} categories'
        ))
