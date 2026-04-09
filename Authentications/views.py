import random
import string
from datetime import timedelta

from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone

from .models import UserProfile, OTP, PasswordResetToken, LoginActivity
from Doctors.models import Doctor
from Patients.models import Patient
from Pharmacy.models import PharmacyStore


# ──────────────────────────────────────────────
#  Helpers
# ──────────────────────────────────────────────

def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


def get_client_ip(request):
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_login(request, user, method, success=True):
    LoginActivity.objects.create(
        user=user,
        login_method=method,
        ip_address=get_client_ip(request),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        is_successful=success,
    )


def send_otp_email(user, otp_code, purpose='login'):
    subject = 'Your OTP Code - Karki Polyclinic'
    message = f'Your OTP code is: {otp_code}\nThis code expires in 5 minutes.'
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL',
                         'noreply@karkipolyclinic.com')
    send_mail(subject, message, from_email, [user.email])


def create_otp(user, otp_type, purpose):
    OTP.objects.filter(user=user, otp_type=otp_type,
                       purpose=purpose, is_used=False).update(is_used=True)
    otp_code = generate_otp()
    otp = OTP.objects.create(
        user=user,
        otp_code=otp_code,
        otp_type=otp_type,
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    return otp


ROLE_DASHBOARD_MAP = {
    'patient': '/patients/dashboard/',
    'doctor': '/doctors/dashboard/',
    'admin': '/admins/dashboard/',
    'pharmacist': '/pharmacy/dashboard/',
}


def get_dashboard_url(role):
    return ROLE_DASHBOARD_MAP.get(role, '/')


# ──────────────────────────────────────────────
#  Register (unified - select role)
# ──────────────────────────────────────────────

def register_view(request, role='patient'):
    role_choices = UserProfile.ROLE_CHOICES
    template = f'authentications/{role}-register.html'

    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        selected_role = request.POST.get('role', '').strip() or role
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not phone:
            messages.error(request, 'Phone number is required.')
            return render(request, template, {'roles': role_choices, 'role': role})

        if selected_role not in dict(role_choices):
            messages.error(request, 'Please select a valid role.')
            return render(request, template, {'roles': role_choices, 'role': role})

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, template, {'roles': role_choices, 'role': role})

        if UserProfile.objects.filter(phone=phone).exists():
            messages.error(
                request, 'An account with this phone number already exists.')
            return render(request, template, {'roles': role_choices, 'role': role})

        username = phone
        base_username = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        user = User.objects.create_user(
            username=username,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )
        UserProfile.objects.create(user=user, phone=phone, role=selected_role)

        # Create role-specific profile
        if selected_role == 'doctor':
            Doctor.objects.get_or_create(user=user, defaults={
                'display_name': f"{first_name} {last_name}".strip(),
            })
        elif selected_role == 'patient':
            Patient.objects.get_or_create(user=user)
        elif selected_role == 'pharmacist':
            pharmacy_name = request.POST.get('pharmacy_name', '').strip() or f"{first_name}'s Pharmacy"
            PharmacyStore.objects.get_or_create(user=user, defaults={
                'name': pharmacy_name,
                'phone': phone,
            })

        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, 'Account created successfully!')
        return redirect(get_dashboard_url(selected_role))

    return render(request, template, {'roles': role_choices, 'role': role})


# ──────────────────────────────────────────────
#  Login (unified - phone + password + role)
# ──────────────────────────────────────────────

def login_view(request, role='patient'):
    roles = UserProfile.ROLE_CHOICES
    template = f'authentications/{role}-login.html'

    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()
        password = request.POST.get('password', '')
        post_role = request.POST.get('role', '').strip() or role
        remember = request.POST.get('remember_me')

        if post_role not in dict(roles):
            messages.error(request, 'Please select a valid role.')
            return render(request, template, {'roles': roles, 'role': role})

        try:
            profile = UserProfile.objects.get(phone=phone, role=post_role)
            user_obj = profile.user
        except UserProfile.DoesNotExist:
            messages.error(request, 'Invalid phone number or password.')
            return render(request, template, {'roles': roles, 'role': role})

        user = authenticate(
            request, username=user_obj.username, password=password)
        if user is not None:
            login(request, user)
            if not remember:
                request.session.set_expiry(0)
            log_login(request, user, 'phone', success=True)

            # Ensure role-specific profile exists
            if post_role == 'doctor':
                Doctor.objects.get_or_create(user=user, defaults={
                    'display_name': user.get_full_name(),
                })
            elif post_role == 'patient':
                Patient.objects.get_or_create(user=user)
            elif post_role == 'pharmacist':
                PharmacyStore.objects.get_or_create(user=user, defaults={
                    'name': f"{user.first_name}'s Pharmacy",
                    'phone': phone,
                })

            messages.success(request, 'Logged in successfully!')

            # Redirect to ?next= URL if provided (from modal), else dashboard
            next_url = request.POST.get('next', '').strip()
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect(get_dashboard_url(post_role))
        else:
            log_login(request, user_obj, 'phone', success=False)
            messages.error(request, 'Invalid phone number or password.')

    return render(request, template, {'roles': roles, 'role': role})


def verify_otp_view(request):
    user_id = request.session.get('otp_user_id')
    otp_type = request.session.get('otp_type')
    otp_purpose = request.session.get('otp_purpose')

    if not user_id:
        messages.error(request, 'Session expired. Please try again.')
        return redirect('Authentications:login')

    if request.method == 'POST':
        otp_code = request.POST.get('otp_code', '').strip()

        try:
            user_obj = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            messages.error(request, 'Invalid session.')
            return redirect('Authentications:login')

        otp = OTP.objects.filter(
            user=user_obj,
            otp_code=otp_code,
            otp_type=otp_type,
            purpose=otp_purpose,
            is_used=False,
        ).order_by('-created_at').first()

        if otp and not otp.is_expired:
            otp.is_used = True
            otp.save()

            if otp_purpose == 'login':
                login(request, user_obj,
                      backend='django.contrib.auth.backends.ModelBackend')
                method = 'otp_email' if otp_type == 'email' else 'otp_phone'
                log_login(request, user_obj, method, success=True)
                for key in ['otp_user_id', 'otp_type', 'otp_purpose']:
                    request.session.pop(key, None)
                messages.success(request, 'Logged in successfully!')
                return redirect('/')

            elif otp_purpose == 'password_reset':
                request.session['reset_user_id'] = user_obj.pk
                for key in ['otp_user_id', 'otp_type', 'otp_purpose']:
                    request.session.pop(key, None)
                return redirect('Authentications:reset_password')

            elif otp_purpose in ('phone_verification', 'email_verification'):
                profile = user_obj.profile
                if otp_type == 'phone':
                    profile.is_phone_verified = True
                else:
                    profile.is_email_verified = True
                profile.save()
                for key in ['otp_user_id', 'otp_type', 'otp_purpose']:
                    request.session.pop(key, None)
                messages.success(request, 'Verification successful!')
                return redirect('/')
        else:
            messages.error(request, 'Invalid or expired OTP.')

    return render(request, 'authentications/verify-otp.html', {'otp_type': otp_type})


# ──────────────────────────────────────────────
#  Resend OTP
# ──────────────────────────────────────────────

def resend_otp_view(request):
    user_id = request.session.get('otp_user_id')
    otp_type = request.session.get('otp_type')
    otp_purpose = request.session.get('otp_purpose')

    if not user_id:
        messages.error(request, 'Session expired.')
        return redirect('Authentications:login')

    try:
        user_obj = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        messages.error(request, 'Invalid session.')
        return redirect('Authentications:login')

    otp = create_otp(user_obj, otp_type, otp_purpose)
    if otp_type == 'email':
        send_otp_email(user_obj, otp.otp_code, purpose=otp_purpose)
    else:
        print(
            f"[DEV] Resent phone OTP for {user_obj.username}: {otp.otp_code}")

    messages.success(request, 'OTP has been resent.')
    return redirect('Authentications:verify_otp')


# ──────────────────────────────────────────────
#  Forgot Password
# ──────────────────────────────────────────────

def forgot_password_view(request):
    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()

        try:
            profile = UserProfile.objects.get(phone=phone)
            user_obj = profile.user
        except UserProfile.DoesNotExist:
            messages.error(request, 'No account found with this phone number.')
            return render(request, 'authentications/forgot-password.html')

        if user_obj.email:
            otp = create_otp(user_obj, 'email', 'password_reset')
            send_otp_email(user_obj, otp.otp_code, purpose='password_reset')
            request.session['otp_type'] = 'email'
        else:
            otp = create_otp(user_obj, 'phone', 'password_reset')
            print(
                f"[DEV] Password reset OTP for {user_obj.username}: {otp.otp_code}")
            request.session['otp_type'] = 'phone'

        request.session['otp_user_id'] = user_obj.pk
        request.session['otp_purpose'] = 'password_reset'
        messages.success(request, 'Password reset OTP has been sent.')
        return redirect('Authentications:verify_otp')

    return render(request, 'authentications/forgot-password.html')


# ──────────────────────────────────────────────
#  Reset Password (after OTP verification)
# ──────────────────────────────────────────────

def reset_password_view(request):
    user_id = request.session.get('reset_user_id')
    if not user_id:
        messages.error(request, 'Session expired. Please start over.')
        return redirect('Authentications:forgot_password')

    if request.method == 'POST':
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'authentications/reset-password.html')

        try:
            user_obj = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            messages.error(request, 'Invalid session.')
            return redirect('Authentications:forgot_password')

        user_obj.set_password(password)
        user_obj.save()
        request.session.pop('reset_user_id', None)
        messages.success(request, 'Password reset successfully! Please login.')
        return redirect('Authentications:login')

    return render(request, 'authentications/reset-password.html')


# ──────────────────────────────────────────────
#  Change Password (logged-in user)
# ──────────────────────────────────────────────

@login_required
def change_password_view(request):
    if request.method == 'POST':
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not request.user.check_password(current_password):
            messages.error(request, 'Current password is incorrect.')
            return render(request, 'authentications/change-password.html')

        if new_password != confirm_password:
            messages.error(request, 'New passwords do not match.')
            return render(request, 'authentications/change-password.html')

        request.user.set_password(new_password)
        request.user.save()
        update_session_auth_hash(request, request.user)
        messages.success(request, 'Password changed successfully!')
        return redirect('/')

    return render(request, 'authentications/change-password.html')


def logout_view(request):
    logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('/')
