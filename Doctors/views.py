from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Count
from datetime import datetime, timedelta
import json
from Doctors.models import Doctor, DoctorSpeciality, TimeSlot, Notification, Blog
from Doctors.forms import DoctorUserForm, DoctorUserProfileForm, DoctorProfileForm, BlogForm
from Patients.models import Appointment, Patient


def _get_doctor_or_redirect(request, create=False):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'doctor':
        messages.error(request, 'Access denied. Doctor account required.')
        return None, redirect('/')

    doctor = (
        Doctor.objects.filter(user=request.user)
        .select_related('user', 'user__profile')
        .order_by('-created_at')
        .first()
    )
    if create and doctor is None:
        doctor = Doctor.objects.create(
            user=request.user,
            display_name=request.user.get_full_name(),
        )

    if doctor is None:
        messages.error(request, 'Doctor profile not found.')
        return None, redirect('MainApps:home')

    return doctor, None


def _apply_appointment_search(queryset, query):
    if not query:
        return queryset

    return queryset.filter(
        Q(patient__user__profile__unique_id__icontains=query)
        | Q(patient__user__first_name__icontains=query)
        | Q(patient__user__last_name__icontains=query)
        | Q(patient__user__email__icontains=query)
        | Q(first_name__icontains=query)
        | Q(last_name__icontains=query)
        | Q(contact_number__icontains=query)
        | Q(student_name__icontains=query)
        | Q(student_contact_number__icontains=query)
        | Q(nominee_name__icontains=query)
        | Q(nominee_contact_number__icontains=query)
    )


def _apply_patient_search(queryset, query):
    if not query:
        return queryset

    return queryset.filter(
        Q(user__profile__unique_id__icontains=query)
        | Q(user__first_name__icontains=query)
        | Q(user__last_name__icontains=query)
        | Q(user__email__icontains=query)
        | Q(user__profile__phone__icontains=query)
    )


@login_required(login_url='/auth/doctor/login/')
def doctor_dashboard(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

    all_appointments = Appointment.objects.filter(doctor=doctor)
    total_patients = all_appointments.values('patient').distinct().count()
    today_appointments = all_appointments.filter(
        appointment_date__range=(today_start, today_end))
    today_patients_count = today_appointments.values(
        'patient').distinct().count()
    today_appointments_count = today_appointments.count()

    # Pending appointments (for accept/reject)
    pending_appointments = all_appointments.filter(
        status='pending'
    ).select_related(
        'patient', 'patient__user', 'patient__user__profile', 'time_slot'
    ).order_by('-created_at')

    # Recent appointments (non-pending)
    recent_appointments = all_appointments.select_related(
        'patient', 'patient__user', 'patient__user__profile', 'time_slot'
    ).order_by('-appointment_date')[:5]

    upcoming_appointment = all_appointments.filter(
        appointment_date__gte=now,
        status='upcoming',
    ).select_related(
        'patient', 'patient__user', 'patient__user__profile'
    ).order_by('appointment_date').first()

    recent_patients = (
        all_appointments.filter(status__in=['completed', 'upcoming'])
        .order_by('-appointment_date')
        .values_list('patient', flat=True)
        .distinct()[:4]
    )
    recent_patient_objects = Patient.objects.filter(
        id__in=list(recent_patients)
    ).select_related('user', 'user__profile')

    time_slots = doctor.time_slots.filter(
        is_available=True).order_by('day', 'start_time')

    # Notifications
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by('-created_at')[:10]
    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False).count()

    # Chart data: appointments per day for the last 7 days
    chart_labels = []
    chart_appointment_data = []
    chart_patient_data = []
    for i in range(6, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day.replace(hour=23, minute=59,
                              second=59, microsecond=999999)
        chart_labels.append(day.strftime('%a'))
        day_apts = all_appointments.filter(
            appointment_date__range=(day_start, day_end))
        chart_appointment_data.append(day_apts.count())
        chart_patient_data.append(
            day_apts.values('patient').distinct().count())

    # Status breakdown for donut chart
    status_counts = dict(
        all_appointments.values_list('status').annotate(
            c=Count('id')).values_list('status', 'c')
    )

    context = {
        'doctor': doctor,
        'total_patients': total_patients,
        'today_patients_count': today_patients_count,
        'today_appointments_count': today_appointments_count,
        'pending_appointments': pending_appointments,
        'pending_count': pending_appointments.count(),
        'recent_appointments': recent_appointments,
        'upcoming_appointment': upcoming_appointment,
        'recent_patients': recent_patient_objects,
        'time_slots': time_slots,
        'notifications': notifications,
        'unread_count': unread_count,
        'chart_labels': json.dumps(chart_labels),
        'chart_appointment_data': json.dumps(chart_appointment_data),
        'chart_patient_data': json.dumps(chart_patient_data),
        'status_completed': status_counts.get('completed', 0),
        'status_upcoming': status_counts.get('upcoming', 0),
        'status_cancelled': status_counts.get('cancelled', 0),
        'status_pending': status_counts.get('pending', 0),
    }
    return render(request, 'doctors/doctor-dashboard.html', context)


@login_required(login_url='/auth/doctor/login/')
def accept_appointment(request, appointment_id):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        appointment = get_object_or_404(
            Appointment, id=appointment_id, doctor=doctor, status='pending')
        appointment.status = 'upcoming'
        appointment.save()
        from Accounting.services import sync_appointment_billing

        sync_appointment_billing(appointment)

        # Notify the patient
        Notification.objects.create(
            recipient=appointment.patient.user,
            notification_type='appointment',
            title='Appointment Accepted',
            message=f'Dr. {doctor.display_name or doctor.user.get_full_name()} has accepted your appointment on {appointment.appointment_date.strftime("%d %b %Y at %I:%M %p")}.',
        )
        # Notify the doctor
        Notification.objects.create(
            recipient=request.user,
            notification_type='appointment',
            title='Appointment Accepted',
            message=f'You accepted the appointment with {appointment.first_name} {appointment.last_name} on {appointment.appointment_date.strftime("%d %b %Y at %I:%M %p")}.',
        )
        messages.success(
            request, f'Appointment with {appointment.first_name} {appointment.last_name} accepted.')
    return redirect('Doctors:doctor_dashboard')


@login_required(login_url='/auth/doctor/login/')
def reject_appointment(request, appointment_id):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        appointment = get_object_or_404(
            Appointment, id=appointment_id, doctor=doctor, status__in=['pending', 'upcoming'])
        appointment.cancel_reason = request.POST.get(
            'cancel_reason', 'Rejected by doctor.')
        appointment.status = 'cancelled'
        appointment.save()
        from Accounting.services import sync_appointment_billing

        sync_appointment_billing(appointment)

        # Notify the patient
        Notification.objects.create(
            recipient=appointment.patient.user,
            notification_type='cancellation',
            title='Appointment Rejected',
            message=f'Dr. {doctor.display_name or doctor.user.get_full_name()} could not accept your appointment on {appointment.appointment_date.strftime("%d %b %Y at %I:%M %p")}. Reason: {appointment.cancel_reason}',
        )
        Notification.objects.create(
            recipient=request.user,
            notification_type='cancellation',
            title='Appointment Rejected',
            message=f'You rejected the appointment with {appointment.first_name} {appointment.last_name}.',
        )
        messages.info(
            request, f'Appointment with {appointment.first_name} {appointment.last_name} rejected.')
    return redirect('Doctors:doctor_dashboard')


@login_required(login_url='/auth/doctor/login/')
def mark_notification_read(request, notification_id):
    if request.method == 'POST':
        notification = get_object_or_404(
            Notification, id=notification_id, recipient=request.user)
        notification.is_read = True
        notification.save()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
    return redirect('Doctors:doctor_dashboard')


@login_required(login_url='/auth/doctor/login/')
def doctor_profile_settings(request):
    doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    profile = getattr(request.user, 'profile', None)
    if not profile:
        messages.error(request, 'Your account profile is incomplete. Please contact support.')
        return redirect('Doctors:doctor_dashboard')

    if request.method == 'POST':
        user_form = DoctorUserForm(request.POST, instance=request.user)
        profile_form = DoctorUserProfileForm(
            request.POST, request.FILES, instance=profile)
        doctor_form = DoctorProfileForm(request.POST, instance=doctor)

        if user_form.is_valid() and profile_form.is_valid() and doctor_form.is_valid():
            user_form.save()
            profile_form.save()
            doctor_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('Doctors:doctor_profile_settings')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        user_form = DoctorUserForm(instance=request.user)
        profile_form = DoctorUserProfileForm(instance=profile)
        doctor_form = DoctorProfileForm(instance=doctor)

    context = {
        'doctor': doctor,
        'user_form': user_form,
        'profile_form': profile_form,
        'doctor_form': doctor_form,
    }
    return render(request, 'doctors/doctor-profile-settings.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_available_timings(request):
    doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    days = ['monday', 'tuesday', 'wednesday',
            'thursday', 'friday', 'saturday', 'sunday']
    day_labels = {
        'monday': 'Monday', 'tuesday': 'Tuesday', 'wednesday': 'Wednesday',
        'thursday': 'Thursday', 'friday': 'Friday', 'saturday': 'Saturday', 'sunday': 'Sunday',
    }

    # Build slots grouped by day
    slots_by_day = {}
    for day in days:
        slots_by_day[day] = {
            'label': day_labels[day],
            'slots': list(doctor.time_slots.filter(day=day, is_available=True).order_by('start_time')),
        }

    context = {
        'doctor': doctor,
        'days': days,
        'slots_by_day': slots_by_day,
    }
    return render(request, 'doctors/doctor-available-timings.html', context)


@login_required(login_url='/auth/doctor/login/')
def add_time_slot(request):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
        if redirect_response:
            return redirect_response

        day = request.POST.get('day', '').strip().lower()
        start_time = request.POST.get('start_time', '').strip()
        end_time = request.POST.get('end_time', '').strip()

        valid_days = ['monday', 'tuesday', 'wednesday',
                      'thursday', 'friday', 'saturday', 'sunday']
        if day not in valid_days:
            messages.error(request, 'Invalid day selected.')
            return redirect('Doctors:doctor_available_timings')

        if not start_time or not end_time:
            messages.error(request, 'Start time and end time are required.')
            return redirect('Doctors:doctor_available_timings')

        try:
            start_time_obj = datetime.strptime(start_time, '%H:%M').time()
            end_time_obj = datetime.strptime(end_time, '%H:%M').time()
        except ValueError:
            messages.error(request, 'Invalid time format.')
            return redirect('Doctors:doctor_available_timings')

        if start_time_obj >= end_time_obj:
            messages.error(request, 'End time must be after start time.')
            return redirect('Doctors:doctor_available_timings')

        if TimeSlot.objects.filter(
            doctor=doctor,
            day=day,
            start_time=start_time_obj,
            end_time=end_time_obj,
        ).exists():
            messages.error(request, 'This time slot already exists.')
            return redirect('Doctors:doctor_available_timings')

        TimeSlot.objects.create(
            doctor=doctor,
            day=day,
            start_time=start_time_obj,
            end_time=end_time_obj,
            is_available=True,
        )
        messages.success(request, f'Time slot added for {day.capitalize()}.')

    return redirect('Doctors:doctor_available_timings')


@login_required(login_url='/auth/doctor/login/')
def delete_time_slot(request, slot_id):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
        if redirect_response:
            return redirect_response

        slot = TimeSlot.objects.filter(id=slot_id, doctor=doctor).first()
        if slot:
            slot.delete()
            messages.success(request, 'Time slot deleted.')
        else:
            messages.error(request, 'Slot not found.')
    return redirect('Doctors:doctor_available_timings')


@login_required(login_url='/auth/doctor/login/')
def delete_all_slots(request):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
        if redirect_response:
            return redirect_response

        day = request.POST.get('day', '').strip().lower()
        valid_days = [choice[0] for choice in TimeSlot.DAY_CHOICES]
        if day not in valid_days:
            messages.error(request, 'Invalid day selected.')
            return redirect('Doctors:doctor_available_timings')

        deleted_count, _ = TimeSlot.objects.filter(
            doctor=doctor, day=day).delete()
        if deleted_count:
            messages.success(
                request, f'All slots deleted for {day.capitalize()}.')
        else:
            messages.error(request, 'No slots found to delete.')
    return redirect('Doctors:doctor_available_timings')


@login_required(login_url='/auth/doctor/login/')
def save_consultation_fee(request):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request, create=True)
        if redirect_response:
            return redirect_response

        fee = request.POST.get('consultation_fee', '').strip()
        if fee:
            try:
                doctor.consultation_fee = fee
                doctor.save()
                messages.success(request, 'Consultation fee updated.')
            except (ValueError, TypeError):
                messages.error(request, 'Invalid fee amount.')
        else:
            messages.error(request, 'Please enter a fee amount.')
    return redirect('Doctors:doctor_available_timings')


def doctor_profile(request, doctor_id):
    doctor = (
        Doctor.objects.filter(id=doctor_id, is_active=True)
        .select_related('user')
        .prefetch_related('specialities', 'experiences', 'educations', 'time_slots')
        .first()
    )
    if not doctor:
        messages.error(request, 'Doctor not found.')
        return redirect('MainApps:home')

    experiences = doctor.experiences.all()
    specialities = doctor.specialities.all()
    time_slots = doctor.time_slots.filter(is_available=True)
    educations = doctor.educations.all()

    context = {
        'doctor': doctor,
        'experiences': experiences,
        'specialities': specialities,
        'time_slots': time_slots,
        'educations': educations,
    }
    return render(request, 'doctors/doctor-profile.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_request(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    query = request.GET.get('q', '').strip()
    pending_appointments = Appointment.objects.filter(
        doctor=doctor, status='pending'
    ).select_related(
        'patient', 'patient__user', 'patient__user__profile', 'time_slot'
    ).order_by('-created_at')
    pending_appointments = _apply_appointment_search(pending_appointments, query)

    context = {
        'doctor': doctor,
        'pending_appointments': pending_appointments,
        'pending_count': pending_appointments.count(),
        'query': query,
    }
    return render(request, 'doctors/doctor-request.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_speciality(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    specialities = doctor.specialities.all()

    # Group specialities by speciality type
    from collections import OrderedDict
    grouped = OrderedDict()
    for spec in specialities:
        key = spec.speciality
        if key not in grouped:
            grouped[key] = {
                'label': spec.get_speciality_display(),
                'items': [],
            }
        grouped[key]['items'].append(spec)

    # Pending appointments count for sidebar badge
    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'specialities': specialities,
        'grouped_specialities': grouped,
        'speciality_choices': DoctorSpeciality.SPECIALITY_CHOICES,
        'service_choices': DoctorSpeciality.SERVICE_CHOICES,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/doctor-specialities.html', context)


@login_required(login_url='/auth/doctor/login/')
def add_speciality(request):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        speciality = request.POST.get('speciality', '').strip()
        service = request.POST.get('service', '').strip()
        price = request.POST.get('price', '').strip()
        about_service = request.POST.get('about_service', '').strip()

        valid_specialities = [c[0] for c in DoctorSpeciality.SPECIALITY_CHOICES]
        valid_services = [c[0] for c in DoctorSpeciality.SERVICE_CHOICES]

        if speciality not in valid_specialities:
            messages.error(request, 'Invalid speciality selected.')
            return redirect('Doctors:doctor_speciality')

        if service not in valid_services:
            messages.error(request, 'Invalid service selected.')
            return redirect('Doctors:doctor_speciality')

        if not price:
            messages.error(request, 'Price is required.')
            return redirect('Doctors:doctor_speciality')

        try:
            price_val = float(price)
        except (ValueError, TypeError):
            messages.error(request, 'Invalid price amount.')
            return redirect('Doctors:doctor_speciality')

        if DoctorSpeciality.objects.filter(
            doctor=doctor, speciality=speciality, service=service
        ).exists():
            messages.error(request, 'This speciality and service combination already exists.')
            return redirect('Doctors:doctor_speciality')

        DoctorSpeciality.objects.create(
            doctor=doctor,
            speciality=speciality,
            service=service,
            price=price_val,
            about_service=about_service,
        )
        messages.success(request, 'Speciality service added successfully.')
    return redirect('Doctors:doctor_speciality')


@login_required(login_url='/auth/doctor/login/')
def delete_speciality(request, speciality_id):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        spec = DoctorSpeciality.objects.filter(id=speciality_id, doctor=doctor).first()
        if spec:
            spec.delete()
            messages.success(request, 'Service deleted successfully.')
        else:
            messages.error(request, 'Service not found.')
    return redirect('Doctors:doctor_speciality')


@login_required(login_url='/auth/doctor/login/')
def delete_all_specialities(request):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        speciality = request.POST.get('speciality', '').strip()
        deleted_count, _ = DoctorSpeciality.objects.filter(
            doctor=doctor, speciality=speciality).delete()
        if deleted_count:
            messages.success(request, 'All services deleted for that speciality.')
        else:
            messages.error(request, 'No services found to delete.')
    return redirect('Doctors:doctor_speciality')




@login_required(login_url='/auth/doctor/login/')
def my_patients(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    query = request.GET.get('q', '').strip()

    # Get all unique patients who have had appointments with this doctor
    all_appointments = Appointment.objects.filter(doctor=doctor)

    # Active patients: have upcoming or completed appointments
    active_patient_ids = (
        all_appointments.filter(status__in=['upcoming', 'completed'])
        .values_list('patient', flat=True)
        .distinct()
    )
    active_patients = Patient.objects.filter(
        id__in=list(active_patient_ids)
    ).select_related('user', 'user__profile')
    active_patients = _apply_patient_search(active_patients, query)

    # Inactive patients: only have cancelled or pending (no active appointments)
    all_patient_ids = all_appointments.values_list('patient', flat=True).distinct()
    inactive_patient_ids = set(all_patient_ids) - set(active_patient_ids)
    inactive_patients = Patient.objects.filter(
        id__in=list(inactive_patient_ids)
    ).select_related('user', 'user__profile')
    inactive_patients = _apply_patient_search(inactive_patients, query)

    # Get last appointment date for each patient
    from django.db.models import Max
    patient_last_appointments = dict(
        all_appointments.values_list('patient').annotate(
            last_date=Max('appointment_date')
        ).values_list('patient', 'last_date')
    )

    for patient in active_patients:
        patient.last_appointment_date = patient_last_appointments.get(patient.id)
    for patient in inactive_patients:
        patient.last_appointment_date = patient_last_appointments.get(patient.id)

    # Pending count for sidebar
    pending_count = all_appointments.filter(status='pending').count()

    context = {
        'doctor': doctor,
        'active_patients': active_patients,
        'inactive_patients': inactive_patients,
        'active_count': active_patients.count(),
        'inactive_count': inactive_patients.count(),
        'patient_last_appointments': patient_last_appointments,
        'pending_count': pending_count,
        'query': query,
    }
    return render(request, 'doctors/my-patients.html', context)


@login_required(login_url='/auth/doctor/login/')
def appointments(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    query = request.GET.get('q', '').strip()
    all_appointments = Appointment.objects.filter(
        doctor=doctor
    ).select_related(
        'patient', 'patient__user', 'patient__user__profile', 'time_slot'
    )
    all_appointments = _apply_appointment_search(all_appointments, query)

    upcoming_appointments = all_appointments.filter(
        status='upcoming'
    ).order_by('appointment_date')

    cancelled_appointments = all_appointments.filter(
        status='cancelled'
    ).order_by('-appointment_date')

    completed_appointments = all_appointments.filter(
        status='completed'
    ).order_by('-appointment_date')

    # Pending count for sidebar
    pending_count = all_appointments.filter(status='pending').count()

    context = {
        'doctor': doctor,
        'upcoming_appointments': upcoming_appointments,
        'cancelled_appointments': cancelled_appointments,
        'completed_appointments': completed_appointments,
        'upcoming_count': upcoming_appointments.count(),
        'cancelled_count': cancelled_appointments.count(),
        'completed_count': completed_appointments.count(),
        'pending_count': pending_count,
        'query': query,
    }
    return render(request, 'doctors/appointments.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_change_password(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    if request.method == 'POST':
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
        elif new_password != confirm_password:
            messages.error(request, 'New passwords do not match.')
        elif len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
        else:
            request.user.set_password(new_password)
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, 'Password changed successfully!')
            return redirect('Doctors:doctor_dashboard')

    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/doctor-change-password.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_social_media(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    if request.method == 'POST':
        doctor.facebook_url = request.POST.get('facebook_url', '').strip()
        doctor.twitter_url = request.POST.get('twitter_url', '').strip()
        doctor.linkedin_url = request.POST.get('linkedin_url', '').strip()
        doctor.instagram_url = request.POST.get('instagram_url', '').strip()
        doctor.save()
        messages.success(request, 'Social media links updated successfully.')
        return redirect('Doctors:doctor_social_media')

    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/social-media.html', context)




@login_required(login_url='/auth/doctor/login/')
def doctor_blog(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    blogs = Blog.objects.filter(doctor=doctor, status='active')
    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'blogs': blogs,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/doctor-blog.html', context)


@login_required(login_url='/auth/doctor/login/')
def doctor_pending_blog(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    blogs = Blog.objects.filter(doctor=doctor, status='pending')
    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'blogs': blogs,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/doctor-pending-blog.html', context)


@login_required(login_url='/auth/doctor/login/')
def add_blog(request):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    if request.method == 'POST':
        form = BlogForm(request.POST, request.FILES)
        if form.is_valid():
            blog = form.save(commit=False)
            blog.doctor = doctor
            blog.status = 'pending'
            blog.save()
            messages.success(request, 'Blog submitted successfully. It will be visible once approved.')
            return redirect('Doctors:doctor_pending_blog')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BlogForm()

    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'form': form,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/add-blog.html', context)


@login_required(login_url='/auth/doctor/login/')
def edit_blog(request, blog_id):
    doctor, redirect_response = _get_doctor_or_redirect(request)
    if redirect_response:
        return redirect_response

    blog_obj = get_object_or_404(Blog, id=blog_id, doctor=doctor)

    if request.method == 'POST':
        form = BlogForm(request.POST, request.FILES, instance=blog_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Blog updated successfully.')
            return redirect('Doctors:doctor_blog')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = BlogForm(instance=blog_obj)

    pending_count = Appointment.objects.filter(
        doctor=doctor, status='pending').count()

    context = {
        'doctor': doctor,
        'form': form,
        'blog': blog_obj,
        'pending_count': pending_count,
    }
    return render(request, 'doctors/edit-blog.html', context)


@login_required(login_url='/auth/doctor/login/')
def delete_blog(request, blog_id):
    if request.method == 'POST':
        doctor, redirect_response = _get_doctor_or_redirect(request)
        if redirect_response:
            return redirect_response

        blog_obj = get_object_or_404(Blog, id=blog_id, doctor=doctor)
        blog_obj.status = 'inactive'
        blog_obj.save()
        messages.success(request, 'Blog marked as inactive.')
    return redirect('Doctors:doctor_blog')
