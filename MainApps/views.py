from django.shortcuts import render
from django.db.models import Count
from MainApps.models import HighLightedDoctor
from Doctors.models import DoctorSpeciality
from MainApps.models import Banner
from Doctors.models import Doctor
from Laboratory.models import TestCategory, TestPackage, LabTest


def home(request):
    # Highlighted doctors with related data
    highlighted_doctors = (
        HighLightedDoctor.objects
        .filter(is_active=True, doctor__is_active=True)
        .select_related('doctor', 'doctor__user')
    )

    # Specialities with real doctor counts (distinct doctors per speciality)
    specialities = (
        DoctorSpeciality.objects
        .values('speciality')
        .annotate(doctor_count=Count('doctor', distinct=True))
        .order_by('-doctor_count')
    )

    # Map speciality keys to display names
    speciality_map = dict(DoctorSpeciality.SPECIALITY_CHOICES)
    speciality_list = []
    for s in specialities:
        speciality_list.append({
            'key': s['speciality'],
            'name': speciality_map.get(s['speciality'], s['speciality']),
            'doctor_count': s['doctor_count'],
        })
    banner_list = Banner.objects.filter(is_active=True).order_by('-created_at')

    # Laboratory data for homepage
    lab_categories = TestCategory.objects.filter(is_active=True).prefetch_related('tests')
    lab_packages = TestPackage.objects.filter(is_active=True).prefetch_related('tests')[:6]
    popular_tests = LabTest.objects.filter(is_active=True)[:8]

    context = {
        'highlighted_doctors': highlighted_doctors,
        'speciality_list': speciality_list,
        'banner_list': banner_list,
        'lab_categories': lab_categories,
        'lab_packages': lab_packages,
        'popular_tests': popular_tests,
    }
    return render(request, 'mainapps/home.html', context)



def doctor_list(request):
    doctors = Doctor.objects.filter(is_active=True).select_related('user').prefetch_related('specialities')
    specialities = DoctorSpeciality.objects.values_list('speciality', flat=True).distinct()
    context = {
        'doctors': doctors,
        'specialities': specialities,
    }
    return render(request, 'mainapps/doctor-list.html', context)