from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ObjectDoesNotExist
from django.db.utils import DatabaseError, OperationalError, ProgrammingError
from django.db.models import Count, F, Q
from django.urls import reverse
from datetime import date
from Accounting.utils import accounting_tables_ready
from Pharmacy.models import Product, PharmacyStore, Order, OrderItem, Purchase, Supplier, Cart, CartItem
from Pharmacy.forms import (
    ProductForm, ProductImageFormSet,
    PharmacyProfileForm, PharmacySettingsForm, ChangePasswordForm,
    PurchaseForm, SupplierForm,
)


def _public_product_queryset():
    return Product.objects.filter(is_active=True).select_related('pharmacy').order_by('-created_at')


def _shop_categories():
    category_counts = {
        item['category']: item['total']
        for item in Product.objects.filter(is_active=True)
        .values('category')
        .annotate(total=Count('id'))
    }
    return [
        {
            'value': value,
            'label': label,
            'count': category_counts[value],
        }
        for value, label in Product.CATEGORY_CHOICES
        if category_counts.get(value)
    ]


def pharmacy_home(request):
    products = _public_product_queryset()
    available_products = products.filter(stock_quantity__gt=0)
    featured_products = list(available_products[:8]) or list(products[:8])
    flash_sale_products = list(
        available_products.filter(original_price__isnull=False, original_price__gt=F('price'))[:4]
    )

    if len(flash_sale_products) < 4:
        existing_ids = [product.pk for product in flash_sale_products]
        flash_sale_products.extend(
            list(available_products.exclude(pk__in=existing_ids)[: 4 - len(flash_sale_products)])
        )

    health_concern_config = [
        ('general', 'General Health', 'assets/img/icons/health-icon-1.svg', ''),
        ('family_care', 'Family Care', 'assets/img/icons/health-icon-2.svg', 'two'),
        ('heart', 'Heart Care', 'assets/img/icons/health-icon-3.svg', 'three'),
        ('ortho', 'Orthopedic Care', 'assets/img/icons/health-icon-4.svg', 'four'),
        ('diabetes', 'Diabetes Care', 'assets/img/icons/health-icon-5.svg', 'five'),
        ('skin', 'Skin Care', 'assets/img/icons/health-icon-6.svg', 'six'),
    ]
    available_categories = {item['value'] for item in _shop_categories()}
    health_concerns = [
        {
            'category': category,
            'label': label,
            'icon': icon,
            'css_class': css_class,
        }
        for category, label, icon, css_class in health_concern_config
        if category in available_categories
    ]

    cart_count = 0
    if request.user.is_authenticated:
        cart_count = CartItem.objects.filter(cart__user=request.user).count()

    return render(request, 'pharmacy/pharmacy-home.html', {
        'featured_products': featured_products,
        'flash_sale_products': flash_sale_products,
        'trending_products': featured_products,
        'health_concerns': health_concerns,
        'cart_count': cart_count,
    })


def shop_products(request):
    products = _public_product_queryset()
    categories = _shop_categories()
    available_category_values = {item['value'] for item in categories}

    selected_category = request.GET.get('category', '').strip()
    if selected_category in available_category_values:
        products = products.filter(category=selected_category)
    else:
        selected_category = ''

    search_query = request.GET.get('q', '').strip()
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(manufacturer__icontains=search_query)
            | Q(description__icontains=search_query)
        )

    return render(request, 'pharmacy/shop-products.html', {
        'products': products,
        'categories': categories,
        'selected_category': selected_category,
        'search_query': search_query,
    })


@login_required(login_url='/auth/pharmacist/login/')
def pharmacy_dashboard(request):
    profile = getattr(request.user, 'profile', None)
    if not profile or profile.role != 'pharmacist':
        messages.error(request, 'Access denied. Pharmacist account required.')
        return redirect('/')

    pharmacy_store = PharmacyStore.objects.filter(user=request.user).first()
    if not pharmacy_store:
        messages.warning(request, 'Please set up your pharmacy profile first.')
        return redirect('Pharmacy:profile')

    today = date.today()
    products = Product.objects.filter(pharmacy=pharmacy_store, is_active=True)
    all_orders = Order.objects.filter(items__product__pharmacy=pharmacy_store).distinct()

    # Today's sales
    today_orders = all_orders.filter(created_at__date=today)
    today_sales = sum(
        item.subtotal
        for order in today_orders.prefetch_related('items')
        for item in order.items.filter(product__pharmacy=pharmacy_store)
    )

    # Total sales (all time)
    total_sales = sum(
        item.subtotal
        for order in all_orders.prefetch_related('items')
        for item in order.items.filter(product__pharmacy=pharmacy_store)
    )

    # Today's expenses (purchases)
    today_purchases = Purchase.objects.filter(pharmacy=pharmacy_store, purchase_date=today)
    today_expense = sum(p.total_cost for p in today_purchases)

    # Product stats
    total_products = products.count()
    out_of_stock = products.filter(stock_quantity__lte=0).count()
    expired_count = products.filter(expiry_date__lt=today).count()
    low_stock = products.filter(stock_quantity__gt=0, stock_quantity__lte=10).count()

    # Orders stats
    total_orders = all_orders.count()
    pending_orders = all_orders.filter(status='pending').count()
    processing_orders = all_orders.filter(status='processing').count()
    delivered_orders = all_orders.filter(status='delivered').count()

    # Suppliers
    supplier_count = Supplier.objects.filter(pharmacy=pharmacy_store, is_active=True).count()

    # Recent orders
    recent_orders = all_orders.order_by('-created_at')[:5]

    # Monthly sales for chart (last 6 months)
    from datetime import timedelta
    monthly_sales = []
    monthly_labels = []
    for i in range(5, -1, -1):
        month_start = (today.replace(day=1) - timedelta(days=30 * i))
        month_start = month_start.replace(day=1)
        if month_start.month == 12:
            month_end = month_start.replace(year=month_start.year + 1, month=1, day=1)
        else:
            month_end = month_start.replace(month=month_start.month + 1, day=1)
        month_orders = all_orders.filter(created_at__date__gte=month_start, created_at__date__lt=month_end)
        month_total = sum(
            item.subtotal
            for order in month_orders.prefetch_related('items')
            for item in order.items.filter(product__pharmacy=pharmacy_store)
        )
        monthly_labels.append(month_start.strftime('%b %Y'))
        monthly_sales.append(float(month_total))

    # Category distribution for chart
    category_data = (
        products.values('category')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    category_labels = [dict(Product.CATEGORY_CHOICES).get(c['category'], c['category']) for c in category_data]
    category_values = [c['count'] for c in category_data]

    # Order status for pie chart
    order_status_labels = ['Pending', 'Processing', 'Shipped', 'Delivered', 'Cancelled']
    order_status_values = [
        all_orders.filter(status='pending').count(),
        all_orders.filter(status='processing').count(),
        all_orders.filter(status='shipped').count(),
        all_orders.filter(status='delivered').count(),
        all_orders.filter(status='cancelled').count(),
    ]

    context = {
        'pharmacy': pharmacy_store,
        'today_sales': today_sales,
        'total_sales': total_sales,
        'today_expense': today_expense,
        'total_products': total_products,
        'out_of_stock': out_of_stock,
        'expired_count': expired_count,
        'low_stock': low_stock,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'processing_orders': processing_orders,
        'delivered_orders': delivered_orders,
        'supplier_count': supplier_count,
        'recent_orders': recent_orders,
        'monthly_labels': monthly_labels,
        'monthly_sales': monthly_sales,
        'category_labels': category_labels,
        'category_values': category_values,
        'order_status_labels': order_status_labels,
        'order_status_values': order_status_values,
    }
    return render(request, 'pharmacy/pharmacy-dashboard.html', context)


# ─── PRODUCT VIEWS ───────────────────────────────────────────────

@login_required(login_url='/auth/pharmacist/login/')
def add_product(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        formset = ProductImageFormSet(request.POST, request.FILES)
        if form.is_valid() and formset.is_valid():
            try:
                product = form.save(commit=False)
                product.pharmacy = pharmacy_store
                product.save()
                formset.instance = product
                formset.save()
                messages.success(request, f'Product "{product.name}" has been added successfully!')
                return redirect('Pharmacy:products')
            except Exception as e:
                messages.error(request, f'An error occurred: {e}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProductForm()
        formset = ProductImageFormSet()
    return render(request, 'pharmacy/add-product.html', {
        'form': form,
        'formset': formset
    })


@login_required(login_url='/auth/pharmacist/login/')
def edit_product(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    product = get_object_or_404(Product, pk=pk, pharmacy=pharmacy_store)

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        formset = ProductImageFormSet(request.POST, request.FILES, instance=product)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, f'Product "{product.name}" updated successfully!')
            return redirect('Pharmacy:products')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = ProductForm(instance=product)
        formset = ProductImageFormSet(instance=product)

    return render(request, 'pharmacy/edit-product.html', {
        'form': form,
        'formset': formset,
        'product': product
    })


@login_required(login_url='/auth/pharmacist/login/')
def outstock(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    outstock_products = Product.objects.filter(
        pharmacy=pharmacy_store,
        stock_quantity__lte=0,
        is_active=True,
    )
    return render(request, 'pharmacy/outstock.html', {
        'outstock_product': outstock_products
    })


@login_required(login_url='/auth/pharmacist/login/')
def expired_product(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    expired_products = Product.objects.filter(
        pharmacy=pharmacy_store,
        expiry_date__lt=date.today(),
        is_active=True,
    )
    return render(request, 'pharmacy/expired.html', {
        'expired_products': expired_products
    })


@login_required(login_url='/auth/pharmacist/login/')
def delete_product(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    prod = get_object_or_404(Product, pk=pk, pharmacy=pharmacy_store)
    if request.method == 'POST':
        name = prod.name
        prod.is_active = False
        prod.save()
        messages.success(request, f'Product "{name}" deleted successfully!')
    return redirect('Pharmacy:products')


@login_required(login_url='/auth/pharmacist/login/')
def product(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    prod = Product.objects.filter(pharmacy=pharmacy_store, is_active=True).order_by('-created_at')
    return render(request, 'pharmacy/products.html', {'products': prod})


# ─── PROFILE & SETTINGS ──────────────────────────────────────────

@login_required(login_url='/auth/pharmacist/login/')
def pharmacy_profile(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    user = request.user

    if request.method == 'POST':
        form = PharmacyProfileForm(request.POST, request.FILES, instance=pharmacy_store)
        if form.is_valid():
            user.first_name = form.cleaned_data['first_name']
            user.last_name = form.cleaned_data['last_name']
            user.email = form.cleaned_data['email']
            user.save()
            form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('Pharmacy:profile')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PharmacyProfileForm(
            instance=pharmacy_store,
            initial={
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
            }
        )

    return render(request, 'pharmacy/profile.html', {
        'form': form,
        'pharmacy': pharmacy_store,
    })


@login_required(login_url='/auth/pharmacist/login/')
def pharmacy_settings(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)

    if request.method == 'POST':
        form = PharmacySettingsForm(request.POST, request.FILES, instance=pharmacy_store)
        if form.is_valid():
            form.save()
            messages.success(request, 'Settings updated successfully!')
            return redirect('Pharmacy:settings')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PharmacySettingsForm(instance=pharmacy_store)

    return render(request, 'pharmacy/settings.html', {
        'form': form,
        'pharmacy': pharmacy_store,
    })


@login_required(login_url='/auth/pharmacist/login/')
def change_password(request):
    if request.method == 'POST':
        form = ChangePasswordForm(request.POST)
        if form.is_valid():
            if not request.user.check_password(form.cleaned_data['old_password']):
                messages.error(request, 'Old password is incorrect.')
            else:
                request.user.set_password(form.cleaned_data['new_password'])
                request.user.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Password changed successfully!')
            return redirect('Pharmacy:profile')
    return redirect('Pharmacy:profile')


# ─── SALES (ORDERS) ──────────────────────────────────────────────

@login_required(login_url='/auth/pharmacist/login/')
def sales(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    orders = Order.objects.filter(
        items__product__pharmacy=pharmacy_store
    ).distinct().order_by('-created_at')
    return render(request, 'pharmacy/sales.html', {
        'orders': orders,
    })


@login_required(login_url='/auth/pharmacist/login/')
def order_list(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    orders = Order.objects.filter(
        items__product__pharmacy=pharmacy_store
    ).distinct().order_by('-created_at')
    return render(request, 'pharmacy/order.html', {
        'orders': orders,
    })


# ─── PURCHASE VIEWS ──────────────────────────────────────────────

@login_required(login_url='/auth/pharmacist/login/')
def purchase_list(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    purchases = Purchase.objects.filter(pharmacy=pharmacy_store)
    return render(request, 'pharmacy/purchase.html', {
        'purchases': purchases,
    })


@login_required(login_url='/auth/pharmacist/login/')
def add_purchase(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    if request.method == 'POST':
        form = PurchaseForm(request.POST, pharmacy=pharmacy_store)
        if form.is_valid():
            purchase = form.save(commit=False)
            purchase.pharmacy = pharmacy_store
            purchase.save()
            # Update product stock
            purchase.product.stock_quantity += purchase.quantity
            purchase.product.in_stock = True
            purchase.product.save()
            messages.success(request, 'Purchase recorded successfully!')
            return redirect('Pharmacy:purchase')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PurchaseForm(pharmacy=pharmacy_store)
    return render(request, 'pharmacy/add-purchase.html', {
        'form': form,
    })


@login_required(login_url='/auth/pharmacist/login/')
def edit_purchase(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    purchase = get_object_or_404(Purchase, pk=pk, pharmacy=pharmacy_store)
    old_quantity = purchase.quantity

    if request.method == 'POST':
        form = PurchaseForm(request.POST, instance=purchase, pharmacy=pharmacy_store)
        if form.is_valid():
            purchase = form.save()
            # Adjust stock for quantity change
            quantity_diff = purchase.quantity - old_quantity
            purchase.product.stock_quantity += quantity_diff
            purchase.product.save()
            messages.success(request, 'Purchase updated successfully!')
            return redirect('Pharmacy:purchase')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = PurchaseForm(instance=purchase, pharmacy=pharmacy_store)
    return render(request, 'pharmacy/edit-purchase.html', {
        'form': form,
        'purchase': purchase,
    })


@login_required(login_url='/auth/pharmacist/login/')
def delete_purchase(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    purchase = get_object_or_404(Purchase, pk=pk, pharmacy=pharmacy_store)
    if request.method == 'POST':
        # Reverse stock change
        purchase.product.stock_quantity -= purchase.quantity
        if purchase.product.stock_quantity < 0:
            purchase.product.stock_quantity = 0
        purchase.product.save()
        purchase.delete()
        messages.success(request, 'Purchase deleted successfully!')
    return redirect('Pharmacy:purchase')


# ─── SUPPLIER VIEWS ──────────────────────────────────────────────

@login_required(login_url='/auth/pharmacist/login/')
def supplier_list(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    suppliers = Supplier.objects.filter(pharmacy=pharmacy_store, is_active=True)
    return render(request, 'pharmacy/supplier.html', {
        'suppliers': suppliers,
    })


@login_required(login_url='/auth/pharmacist/login/')
def add_supplier(request):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    if request.method == 'POST':
        form = SupplierForm(request.POST)
        if form.is_valid():
            supplier = form.save(commit=False)
            supplier.pharmacy = pharmacy_store
            supplier.save()
            messages.success(request, f'Supplier "{supplier.name}" added successfully!')
            return redirect('Pharmacy:supplier')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupplierForm()
    return render(request, 'pharmacy/add-supplier.html', {
        'form': form,
    })


@login_required(login_url='/auth/pharmacist/login/')
def edit_supplier(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    supplier = get_object_or_404(Supplier, pk=pk, pharmacy=pharmacy_store)
    if request.method == 'POST':
        form = SupplierForm(request.POST, instance=supplier)
        if form.is_valid():
            form.save()
            messages.success(request, f'Supplier "{supplier.name}" updated successfully!')
            return redirect('Pharmacy:supplier')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = SupplierForm(instance=supplier)
    return render(request, 'pharmacy/edit-supplier.html', {
        'form': form,
        'supplier': supplier,
    })


@login_required(login_url='/auth/pharmacist/login/')
def delete_supplier(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    supplier = get_object_or_404(Supplier, pk=pk, pharmacy=pharmacy_store)
    if request.method == 'POST':
        name = supplier.name
        supplier.is_active = False
        supplier.save()
        messages.success(request, f'Supplier "{name}" deleted successfully!')
    return redirect('Pharmacy:supplier')


# ─── PRODUCT DETAIL (PUBLIC) ────────────────────────────────────

def product_detail(request, pk):
    prod = get_object_or_404(_public_product_queryset(), pk=pk)
    related = _public_product_queryset().filter(
        category=prod.category
    ).exclude(pk=pk)[:4]
    return render(request, 'pharmacy/product-detail.html', {
        'product': prod,
        'related_products': related,
    })


# ─── CART VIEWS (PATIENT/PUBLIC) ────────────────────────────────

@login_required(login_url='/auth/login/')
def view_cart(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    return render(request, 'pharmacy/cart.html', {
        'cart': cart,
    })


@login_required(login_url='/auth/login/')
def add_to_cart(request, pk):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    prod = get_object_or_404(_public_product_queryset(), pk=pk)
    next_url = request.GET.get('next') or request.META.get('HTTP_REFERER') or reverse('Pharmacy:pharmacy-home')

    if prod.is_expired:
        messages.error(request, f'"{prod.name}" is expired and cannot be added to the cart.')
        return redirect(next_url)

    if prod.stock_quantity <= 0:
        messages.error(request, f'"{prod.name}" is currently out of stock.')
        return redirect(next_url)

    item, created = CartItem.objects.get_or_create(cart=cart, product=prod)
    if not created:
        if item.quantity >= prod.stock_quantity:
            messages.warning(request, f'Only {prod.stock_quantity} unit(s) of "{prod.name}" are available.')
            return redirect(next_url)
        item.quantity += 1
        item.save()
    messages.success(request, f'"{prod.name}" added to cart.')
    return redirect(next_url)


@login_required(login_url='/auth/login/')
def update_cart_item(request, item_id):
    cart = get_object_or_404(Cart, user=request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    if request.method == 'POST':
        qty = request.POST.get('quantity', 1)
        try:
            qty = int(qty)
        except (ValueError, TypeError):
            qty = 1
        if qty < 1:
            item.delete()
            messages.success(request, 'Item removed from cart.')
        elif item.product.stock_quantity <= 0:
            item.delete()
            messages.error(request, f'"{item.product.name}" is no longer in stock and was removed from your cart.')
        elif qty > item.product.stock_quantity:
            item.quantity = item.product.stock_quantity
            item.save()
            messages.warning(
                request,
                f'Quantity updated to {item.product.stock_quantity} for "{item.product.name}" based on current stock.'
            )
        else:
            item.quantity = qty
            item.save()
            messages.success(request, 'Cart updated.')
    return redirect('Pharmacy:cart')


@login_required(login_url='/auth/login/')
def remove_from_cart(request, item_id):
    cart = get_object_or_404(Cart, user=request.user)
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    item.delete()
    messages.success(request, 'Item removed from cart.')
    return redirect('Pharmacy:cart')


@login_required(login_url='/auth/login/')
def clear_cart(request):
    cart = get_object_or_404(Cart, user=request.user)
    cart.items.all().delete()
    messages.success(request, 'Cart cleared.')
    return redirect('Pharmacy:cart')


@login_required(login_url='/auth/login/')
def checkout(request):
    cart = get_object_or_404(Cart, user=request.user)
    if cart.items.count() == 0:
        messages.warning(request, 'Your cart is empty.')
        return redirect('Pharmacy:cart')

    cart_items = list(cart.items.select_related('product').all())
    stock_errors = []
    for item in cart_items:
        if item.product.stock_quantity <= 0:
            stock_errors.append(f'"{item.product.name}" is out of stock.')
        elif item.quantity > item.product.stock_quantity:
            stock_errors.append(
                f'Only {item.product.stock_quantity} unit(s) of "{item.product.name}" are available right now.'
            )
        elif item.product.is_expired:
            stock_errors.append(f'"{item.product.name}" is expired and cannot be ordered.')

    if stock_errors:
        for error in stock_errors:
            messages.error(request, error)
        return redirect('Pharmacy:cart')

    if request.method == 'POST':
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        email = request.POST.get('email', '')
        phone = request.POST.get('phone', '')
        shipping_address = request.POST.get('shipping_address', '')
        order_notes = request.POST.get('order_notes', '')
        payment_method = request.POST.get('payment_method', 'credit_card')

        order = Order.objects.create(
            user=request.user,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            shipping_address=shipping_address,
            order_notes=order_notes,
            payment_method=payment_method,
        )

        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_name=item.product.name,
                price=item.product.price,
                quantity=item.quantity,
            )
            item.product.stock_quantity -= item.quantity
            item.product.save()

        from Accounting.services import sync_pharmacy_billing

        sync_pharmacy_billing(order)
        cart.items.all().delete()
        messages.success(request, f'Order placed successfully! Order #{order.pk}')
        return redirect('Pharmacy:order-success', pk=order.pk)

    return render(request, 'pharmacy/checkout.html', {
        'cart': cart,
    })


@login_required(login_url='/auth/pharmacist/login/')
def update_order_status(request, pk):
    pharmacy_store = get_object_or_404(PharmacyStore, user=request.user)
    order = get_object_or_404(
        Order.objects.filter(items__product__pharmacy=pharmacy_store).distinct(),
        pk=pk,
    )
    if request.method == 'POST':
        new_status = request.POST.get('status', '')
        if new_status in dict(Order.STATUS_CHOICES):
            order.status = new_status
            order.save()
            if accounting_tables_ready():
                from Accounting.services import sync_pharmacy_billing
                sync_pharmacy_billing(order)
            messages.success(request, f'Order #{order.pk} status updated to {order.get_status_display()}.')
        else:
            messages.error(request, 'Invalid status.')
    return redirect('Pharmacy:orders')


@login_required(login_url='/auth/login/')
def order_success(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    billing_record = None
    if accounting_tables_ready():
        try:
            billing_record = order.billing_record
        except (ObjectDoesNotExist, DatabaseError, OperationalError, ProgrammingError):
            billing_record = None
    return render(request, 'pharmacy/order-success.html', {
        'order': order,
        'billing_record': billing_record,
    })
