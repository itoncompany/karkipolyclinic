import re

from django.templatetags.static import static
from django.urls import NoReverseMatch, reverse

from MainApps.models import ClinicDetail, SiteSettings


DASHBOARD_ROUTE_MAP = {
    'patient': 'Patients:patient_dashboard',
    'doctor': 'Doctors:doctor_dashboard',
    'admin': 'Admins:admin_dashboard',
    'pharmacist': 'Pharmacy:pharmacy-dashboard',
}


def _fallback_site_settings():
    return SiteSettings(
        site_name='Karki Polyclinic',
        email='info@karkipolyclinic.com',
        phone='9800000000',
        emergency_phone='9800000000',
    )


def _normalize_nepal_phone(raw_value):
    digits = re.sub(r'\D', '', raw_value or '')
    if digits.startswith('977'):
        digits = digits[3:]

    if not digits:
        return {
            'digits': '',
            'display': '',
            'tel': '',
        }

    return {
        'digits': f'977{digits}',
        'display': f'+977 {digits}',
        'tel': f'+977{digits}',
    }


def _get_dashboard_url(role):
    route_name = DASHBOARD_ROUTE_MAP.get(role)
    if not route_name:
        return ''

    try:
        return reverse(route_name)
    except NoReverseMatch:
        return ''


def main_clinic_info(request):
    clinic_info = ClinicDetail.objects.filter(is_active=True).first()
    site_info = SiteSettings.objects.first() or _fallback_site_settings()

    current_profile = getattr(request.user, 'profile', None) if request.user.is_authenticated else None
    user_role = getattr(current_profile, 'role', '')

    site_phone = _normalize_nepal_phone(site_info.phone)
    site_emergency_phone = _normalize_nepal_phone(site_info.emergency_phone or site_info.phone)
    site_whatsapp = _normalize_nepal_phone(site_info.whatsapp)
    site_logo_url = site_info.logo.url if getattr(site_info, 'logo', None) else static('assets/img/logo.svg')

    return {
        'clinic_info': clinic_info,
        'site_info': site_info,
        'site_logo_url': site_logo_url,
        'site_phone': site_phone,
        'site_emergency_phone': site_emergency_phone,
        'site_whatsapp': site_whatsapp,
        'current_profile': current_profile,
        'user_role': user_role,
        'dashboard_url': _get_dashboard_url(user_role),
    }
