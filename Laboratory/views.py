from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.db.utils import DatabaseError, OperationalError, ProgrammingError
from django.http import FileResponse, Http404, JsonResponse
from django.utils import timezone
from Accounting.utils import accounting_tables_ready
from Patients.models import Patient
from .models import (
    TestCategory, LabTest, TestPackage, LabBooking, LabReport,
    LabCart, LabCartItem,
    CBCResult, RenalResult, LFTResult, LipidResult,
    SerologyResult, DengueResult, WidalResult,
    UPTResult, UrineResult, StoolResult, OtherTestResult,
)


def _get_lab_patient_or_redirect(request, create=False):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'patient':
        messages.error(request, 'Access denied. Patient account required to use laboratory services.')
        return None, redirect('/')

    patient = getattr(request.user, 'patient_profile', None)
    if create and patient is None:
        patient = Patient.objects.create(user=request.user)

    return patient, None


def lab_home(request):
    categories = TestCategory.objects.filter(is_active=True).prefetch_related('tests')
    packages = TestPackage.objects.filter(is_active=True).prefetch_related('tests')
    popular_tests = LabTest.objects.filter(is_active=True)[:8]
    return render(request, 'laboratory/lab-home.html', {
        'categories': categories,
        'packages': packages,
        'popular_tests': popular_tests,
    })


def lab_services(request):
    categories = TestCategory.objects.filter(is_active=True).prefetch_related('tests')
    search = request.GET.get('search', '')
    category_filter = request.GET.get('category', '')
    tests = LabTest.objects.filter(is_active=True)
    if search:
        tests = tests.filter(name__icontains=search)
    if category_filter:
        tests = tests.filter(category__name=category_filter)
    return render(request, 'laboratory/lab-services.html', {
        'categories': categories,
        'tests': tests,
        'search': search,
        'category_filter': category_filter,
    })


def lab_packages(request):
    packages = TestPackage.objects.filter(is_active=True).prefetch_related('tests')
    return render(request, 'laboratory/lab-packages.html', {
        'packages': packages,
    })


# ===================== CART =====================

@login_required(login_url='/auth/patient/login/')
def lab_cart(request):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart, _ = LabCart.objects.get_or_create(user=request.user)
    return render(request, 'laboratory/lab-cart.html', {
        'cart': cart,
    })


@login_required(login_url='/auth/patient/login/')
def add_test_to_cart(request, test_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart, _ = LabCart.objects.get_or_create(user=request.user)
    test = get_object_or_404(LabTest, pk=test_id, is_active=True)
    item, created = LabCartItem.objects.get_or_create(cart=cart, test=test, package=None)
    if created:
        messages.success(request, f'"{test.name}" added to your lab cart.')
    else:
        messages.info(request, f'"{test.name}" is already in your cart.')
    next_url = request.GET.get('next', request.META.get('HTTP_REFERER', '/laboratory/'))
    return redirect(next_url)


@login_required(login_url='/auth/patient/login/')
def add_package_to_cart(request, package_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart, _ = LabCart.objects.get_or_create(user=request.user)
    package = get_object_or_404(TestPackage, pk=package_id, is_active=True)
    existing_package = cart.items.filter(package__isnull=False).exclude(package=package).exists()
    if existing_package:
        messages.error(request, 'You can only add one package at a time. Please remove the existing package first.')
        next_url = request.GET.get('next', request.META.get('HTTP_REFERER', '/laboratory/'))
        return redirect(next_url)

    item, created = LabCartItem.objects.get_or_create(cart=cart, package=package, test=None)
    if created:
        messages.success(request, f'Package "{package.name}" added to your lab cart.')
    else:
        messages.info(request, f'Package "{package.name}" is already in your cart.')
    next_url = request.GET.get('next', request.META.get('HTTP_REFERER', '/laboratory/'))
    return redirect(next_url)


@login_required(login_url='/auth/patient/login/')
def remove_from_lab_cart(request, item_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart = get_object_or_404(LabCart, user=request.user)
    item = get_object_or_404(LabCartItem, pk=item_id, cart=cart)
    if request.method == 'POST':
        item.delete()
        messages.success(request, 'Item removed from cart.')
    return redirect('Laboratory:lab-cart')


@login_required(login_url='/auth/patient/login/')
def clear_lab_cart(request):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart = get_object_or_404(LabCart, user=request.user)
    if request.method == 'POST':
        cart.items.all().delete()
        messages.success(request, 'Cart cleared.')
    return redirect('Laboratory:lab-cart')


# ===================== BOOKING =====================

@login_required(login_url='/auth/patient/login/')
def book_tests(request):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    cart = get_object_or_404(LabCart, user=request.user)
    if cart.item_count == 0:
        messages.warning(request, 'Your cart is empty. Please add tests first.')
        return redirect('Laboratory:lab-services')

    if request.method == 'POST':
        booking_type = request.POST.get('booking_type', 'walk_in')
        preferred_date = request.POST.get('preferred_date')
        preferred_time = request.POST.get('preferred_time') or None
        collection_address = request.POST.get('collection_address', '').strip()
        notes = request.POST.get('notes', '').strip()

        if not preferred_date:
            messages.error(request, 'Please select a preferred date.')
            return render(request, 'laboratory/book-tests.html', {'cart': cart, 'patient': patient})

        try:
            preferred_date_obj = timezone.datetime.strptime(preferred_date, '%Y-%m-%d').date()
        except ValueError:
            messages.error(request, 'Invalid preferred date.')
            return render(request, 'laboratory/book-tests.html', {'cart': cart, 'patient': patient})

        if preferred_date_obj < timezone.localdate():
            messages.error(request, 'Please select today or a future date for your booking.')
            return render(request, 'laboratory/book-tests.html', {'cart': cart, 'patient': patient})

        if booking_type == 'home_collection' and not collection_address:
            messages.error(request, 'Collection address is required for home collection.')
            return render(request, 'laboratory/book-tests.html', {'cart': cart, 'patient': patient})

        package_count = cart.items.filter(package__isnull=False).count()
        if package_count > 1:
            messages.error(request, 'Please keep only one package in your cart before booking.')
            return redirect('Laboratory:lab-cart')

        booking = LabBooking(
            user=request.user,
            patient=patient,
            booking_type=booking_type,
            preferred_date=preferred_date_obj,
            preferred_time=preferred_time,
            collection_address=collection_address,
            notes=notes,
            total_amount=cart.total,
        )
        booking.save()

        for item in cart.items.all():
            if item.test:
                booking.tests.add(item.test)
            if item.package:
                booking.package = item.package
                booking.save()

        from Accounting.services import sync_lab_billing

        sync_lab_billing(booking)
        cart.items.all().delete()
        messages.success(request, f'Booking {booking.booking_id} created successfully!')
        return redirect('Laboratory:booking-detail', booking_id=booking.booking_id)

    return render(request, 'laboratory/book-tests.html', {
        'cart': cart,
        'patient': patient,
    })


@login_required(login_url='/auth/patient/login/')
def my_bookings(request):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    bookings = LabBooking.objects.filter(user=request.user).select_related('report', 'package').prefetch_related('tests')
    return render(request, 'laboratory/my-bookings.html', {
        'bookings': bookings,
    })


@login_required(login_url='/auth/patient/login/')
def booking_detail(request, booking_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    booking = get_object_or_404(LabBooking, booking_id=booking_id, user=request.user)
    billing_record = None
    if accounting_tables_ready():
        try:
            billing_record = booking.billing_record
        except (ObjectDoesNotExist, DatabaseError, OperationalError, ProgrammingError):
            billing_record = None
    report = getattr(booking, 'report', None)
    extra_results = {}
    if report:
        for result in report.extra_results.all().order_by('section', 'order'):
            section_label = result.get_section_display()
            extra_results.setdefault(section_label, []).append(result)
    return render(request, 'laboratory/booking-detail.html', {
        'booking': booking,
        'billing_record': billing_record,
        'report': report,
        'extra_results': extra_results,
    })


# ===================== REPORT =====================

@login_required(login_url='/auth/patient/login/')
def view_report(request, booking_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    booking = get_object_or_404(LabBooking, booking_id=booking_id, user=request.user)
    report = get_object_or_404(LabReport, booking=booking, status__in=['ready', 'delivered'])

    # Gather all result sections
    cbc = getattr(report, 'cbc', None)
    renal = getattr(report, 'renal', None)
    lft = getattr(report, 'lft', None)
    lipid = getattr(report, 'lipid', None)
    serology = getattr(report, 'serology', None)
    dengue = getattr(report, 'dengue', None)
    widal = getattr(report, 'widal', None)
    upt = getattr(report, 'upt', None)
    urine = getattr(report, 'urine', None)
    stool = getattr(report, 'stool', None)
    other_tests = getattr(report, 'other_tests', None)

    extra_results = {}
    for result in report.extra_results.all().order_by('section', 'order'):
        section_label = result.get_section_display()
        extra_results.setdefault(section_label, []).append(result)

    return render(request, 'laboratory/view-report.html', {
        'booking': booking,
        'report': report,
        'cbc': cbc,
        'renal': renal,
        'lft': lft,
        'lipid': lipid,
        'serology': serology,
        'dengue': dengue,
        'widal': widal,
        'upt': upt,
        'urine': urine,
        'stool': stool,
        'other_tests': other_tests,
        'extra_results': extra_results,
    })


@login_required(login_url='/auth/patient/login/')
def download_report(request, booking_id):
    patient, redirect_response = _get_lab_patient_or_redirect(request, create=True)
    if redirect_response:
        return redirect_response

    booking = get_object_or_404(LabBooking, booking_id=booking_id, user=request.user)
    report = get_object_or_404(LabReport, booking=booking, status__in=['ready', 'delivered'])
    if not report.report_file:
        raise Http404
    return FileResponse(
        report.report_file.open('rb'),
        as_attachment=True,
        filename=f"LabReport_{booking.booking_id}_{report.report_date}.pdf",
    )
