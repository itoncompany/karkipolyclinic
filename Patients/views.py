from datetime import datetime

from Accounting.models import BillingRecord
from Accounting.utils import accounting_tables_ready
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from Doctors.models import Doctor, TimeSlot
from Patients.forms import PatientProfileForm, UserForm, UserProfileForm
from Patients.models import Appointment, MedicalRecord, Patient, Prescription


def _get_patient_or_redirect(request, create=False):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'patient':
        messages.error(request, 'Access denied. Patient account required.')
        return None, redirect('/')

    patient = Patient.objects.filter(user=request.user).select_related('user', 'user__profile').first()
    if create and patient is None:
        patient = Patient.objects.create(user=request.user)

    return patient, None


@login_required(login_url='/auth/patient/login/')
def patient_dashboard(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    appointments = Appointment.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user', 'doctor__user__profile', 'time_slot'
    )[:10] if patient else Appointment.objects.none()
    medical_records = MedicalRecord.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user'
    )[:10] if patient else MedicalRecord.objects.none()
    prescriptions = Prescription.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user'
    )[:10] if patient else Prescription.objects.none()
    billing_ready = accounting_tables_ready()
    billings = list(BillingRecord.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user'
    )[:10]) if patient and billing_ready else []
    favourite_doctors = patient.favourite_doctors.select_related(
        'user', 'user__profile'
    ).prefetch_related('specialities')[:4] if patient else Doctor.objects.none()

    context = {
        'patients': patient,
        'appointments': appointments,
        'medical_records': medical_records,
        'prescriptions': prescriptions,
        'billings': billings,
        'billing_ready': billing_ready,
        'favourite_doctors': favourite_doctors,
        'sidebar_active': 'dashboard',
    }
    return render(request, 'patients/patient-dashboard.html', context)


@login_required(login_url='/auth/patient/login/')
def patient_profile_settings(request):
    patient, redirect_response = _get_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    profile = getattr(request.user, 'profile', None)
    if not profile:
        messages.error(request, 'Your account profile is incomplete. Please contact support.')
        return redirect('Patients:patient_dashboard')

    if request.method == 'POST':
        user_form = UserForm(request.POST, instance=request.user)
        profile_form = UserProfileForm(request.POST, request.FILES, instance=profile)
        patient_form = PatientProfileForm(request.POST, instance=patient)

        if user_form.is_valid() and profile_form.is_valid() and patient_form.is_valid():
            user_form.save()
            profile_form.save()
            patient_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('Patients:patient_profile_settings')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        user_form = UserForm(instance=request.user)
        profile_form = UserProfileForm(instance=profile)
        patient_form = PatientProfileForm(instance=patient)

    context = {
        'patients': patient,
        'user_form': user_form,
        'profile_form': profile_form,
        'patient_form': patient_form,
        'sidebar_active': 'settings',
    }
    return render(request, 'patients/patient-profile-settings.html', context)


@login_required(login_url='/auth/patient/login/')
def patient_booking(request, doctor_id):
    patient, redirect_response = _get_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    doctor = Doctor.objects.filter(id=doctor_id, is_active=True).select_related('user', 'user__profile').prefetch_related(
        'specialities', 'time_slots'
    ).first()
    if not doctor:
        messages.error(request, 'Doctor not found.')
        return redirect('MainApps:home')

    specialities = doctor.specialities.all()
    time_slots = doctor.time_slots.filter(is_available=True).order_by('start_time')
    from datetime import time
    morning_slots = [s for s in time_slots if s.start_time < time(12, 0)]
    afternoon_slots = [s for s in time_slots if time(12, 0) <= s.start_time < time(17, 0)]
    evening_slots = [s for s in time_slots if s.start_time >= time(17, 0)]

    if request.method == 'POST':
        time_slot_id = request.POST.get('time_slot_id')
        appointment_date = request.POST.get('appointment_date')
        symptoms = request.POST.get('symptoms', '').strip()
        reason = request.POST.get('reason', '').strip()
        appointment_for = request.POST.get('appointment_for', 'self')
        patient_type = request.POST.get('patient_type', 'opd').strip() or 'opd'
        ward_name = request.POST.get('ward_name', '').strip()
        attachment = request.FILES.get('attachment')
        student_name = request.POST.get('student_name', '').strip()
        student_age = request.POST.get('student_age', '').strip()
        student_school_name = request.POST.get('student_school_name', '').strip()
        student_class_name = request.POST.get('student_class_name', '').strip()
        student_contact_number = request.POST.get('student_contact_number', '').strip()
        nominee_name = request.POST.get('nominee_name', '').strip()
        nominee_relationship = request.POST.get('nominee_relationship', '').strip()
        nominee_contact_number = request.POST.get('nominee_contact_number', '').strip()

        last_name = request.POST.get('last_name', '').strip() or patient.user.last_name
        location = request.POST.get('location', '').strip() or patient.address
        contact_number = request.POST.get('contact_number', '').strip() or patient.phone_number

        if not time_slot_id or not appointment_date:
            messages.error(request, 'Please select a date and time slot.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        try:
            appointment_day = datetime.strptime(appointment_date, '%Y-%m-%d').date()
        except (ValueError, TypeError):
            messages.error(request, 'Invalid date format.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        if appointment_day < timezone.localdate():
            messages.error(request, 'Please choose today or a future date for your appointment.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        time_slot = TimeSlot.objects.filter(id=time_slot_id, doctor=doctor, is_available=True).first()
        if not time_slot:
            messages.error(request, 'The selected time slot is no longer available.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        appt_datetime = datetime.combine(appointment_day, time_slot.start_time)
        if timezone.is_naive(appt_datetime):
            appt_datetime = timezone.make_aware(appt_datetime, timezone.get_current_timezone())

        if appt_datetime < timezone.now():
            messages.error(request, 'Please choose a future appointment time.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        duplicate_exists = Appointment.objects.filter(
            patient=patient,
            doctor=doctor,
            time_slot=time_slot,
            appointment_date=appt_datetime,
            status__in=['pending', 'upcoming'],
        ).exists()
        if duplicate_exists:
            messages.error(request, 'You already have an appointment request for this doctor at that time.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        if patient_type not in {'opd', 'ipd', 'emergency'}:
            messages.error(request, 'Invalid patient type selected.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        student_age_value = None
        if student_age:
            try:
                student_age_value = int(student_age)
            except ValueError:
                messages.error(request, 'Student age must be a valid number.')
                return redirect('Patients:patient_booking', doctor_id=doctor.id)

            if student_age_value < 0:
                messages.error(request, 'Student age cannot be negative.')
                return redirect('Patients:patient_booking', doctor_id=doctor.id)

        if appointment_for == 'student':
            if not student_name:
                messages.error(request, 'Student name is required for student appointments.')
                return redirect('Patients:patient_booking', doctor_id=doctor.id)
            if not (student_contact_number or contact_number):
                messages.error(request, 'Please provide a student or primary contact number.')
                return redirect('Patients:patient_booking', doctor_id=doctor.id)
            if not nominee_name or not nominee_contact_number:
                messages.error(request, 'Nominee name and nominee contact are required for student appointments.')
                return redirect('Patients:patient_booking', doctor_id=doctor.id)

        if patient_type == 'ipd' and not ward_name:
            messages.error(request, 'Ward name is required for IPD appointments.')
            return redirect('Patients:patient_booking', doctor_id=doctor.id)

        if not ward_name and patient_type == 'opd':
            ward_name = 'OPD'
        elif not ward_name and patient_type == 'emergency':
            ward_name = 'Emergency'

        appointment = Appointment(
            patient=patient,
            doctor=doctor,
            time_slot=time_slot,
            appointment_date=appt_datetime,
            symptoms=symptoms,
            reason=reason,
            appointment_for=appointment_for,
            status='pending',
            first_name=patient.user.first_name or patient.display_name,
            last_name=last_name,
            location=location,
            contact_number=contact_number,
            patient_type=patient_type,
            ward_name=ward_name,
            student_name=student_name,
            student_age=student_age_value,
            student_school_name=student_school_name,
            student_class_name=student_class_name,
            student_contact_number=student_contact_number,
            nominee_name=nominee_name,
            nominee_relationship=nominee_relationship,
            nominee_contact_number=nominee_contact_number,
        )
        if attachment:
            appointment.attachment = attachment
        appointment.save()
        from Accounting.services import sync_appointment_billing

        sync_appointment_billing(appointment)

        messages.success(request, 'Appointment booked successfully!')
        return redirect('Patients:patient_dashboard')

    context = {
        'doctor': doctor,
        'patient': patient,
        'specialities': specialities,
        'time_slots': time_slots,
        'morning_slots': morning_slots,
        'afternoon_slots': afternoon_slots,
        'evening_slots': evening_slots,
    }
    return render(request, 'patients/patient-booking.html', context)


@login_required(login_url='/auth/patient/login/')
def patient_appointment(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    upcoming = Appointment.objects.filter(
        patient=patient, status__in=['pending', 'upcoming']
    ).select_related('doctor', 'doctor__user', 'time_slot').order_by('-appointment_date')
    cancelled = Appointment.objects.filter(
        patient=patient, status='cancelled'
    ).select_related('doctor', 'doctor__user', 'time_slot').order_by('-appointment_date')
    completed = Appointment.objects.filter(
        patient=patient, status='completed'
    ).select_related('doctor', 'doctor__user', 'time_slot').order_by('-appointment_date')

    context = {
        'patients': patient,
        'upcoming_appointments': upcoming,
        'cancelled_appointments': cancelled,
        'completed_appointments': completed,
        'upcoming_count': upcoming.count(),
        'cancelled_count': cancelled.count(),
        'completed_count': completed.count(),
        'sidebar_active': 'appointments',
    }
    return render(request, 'patients/patient-appointments.html', context)


@login_required(login_url='/auth/patient/login/')
def patient_favourite_doctors(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    favourite_doctors = patient.favourite_doctors.select_related('user').prefetch_related(
        'specialities'
    ).all() if patient else Doctor.objects.none()
    context = {
        'patients': patient,
        'favourite_doctors': favourite_doctors,
        'sidebar_active': 'favourites',
    }
    return render(request, 'patients/patients-favourite-doctors.html', context)


@login_required(login_url='/auth/patient/login/')
def toggle_favourite_doctor(request, doctor_id):
    patient, redirect_response = _get_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    if request.method == 'POST':
        doctor = Doctor.objects.filter(id=doctor_id, is_active=True).first()
        if doctor:
            if patient.favourite_doctors.filter(id=doctor_id).exists():
                patient.favourite_doctors.remove(doctor)
                messages.success(request, f'Dr. {doctor.display_name or doctor.user.first_name} removed from favourites.')
            else:
                patient.favourite_doctors.add(doctor)
                messages.success(request, f'Dr. {doctor.display_name or doctor.user.first_name} added to favourites.')
        else:
            messages.error(request, 'Doctor not found.')

    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('Patients:patient_favourite_doctors')


@login_required(login_url='/auth/patient/login/')
def medical_details(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    context = {
        'patients': patient,
        'sidebar_active': 'vitals',
    }
    return render(request, 'patients/medical-details.html', context)


@login_required(login_url='/auth/patient/login/')
def medical_records(request):
    patient, redirect_response = _get_patient_or_redirect(request)
    if redirect_response:
        return redirect_response

    records = MedicalRecord.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user', 'doctor__user__profile'
    ) if patient else MedicalRecord.objects.none()
    prescriptions = Prescription.objects.filter(patient=patient).select_related(
        'doctor', 'doctor__user', 'doctor__user__profile'
    ).prefetch_related('items') if patient else Prescription.objects.none()
    context = {
        'patients': patient,
        'medical_records': records,
        'prescriptions': prescriptions,
        'sidebar_active': 'medical_records',
    }
    return render(request, 'patients/medical-records.html', context)
