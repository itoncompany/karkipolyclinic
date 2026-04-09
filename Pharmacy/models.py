from django.db import models
from django.contrib.auth.models import User
import random
import string

class PharmacyStore(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='pharmacy_profile')
    name = models.CharField(max_length=300)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    location = models.CharField(max_length=300, blank=True)
    image = models.ImageField(upload_to='pharmacy/stores/', blank=True)
    is_open_24hrs = models.BooleanField(default=False)
    home_delivery = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']




class Product(models.Model):

    CATEGORY_CHOICES = [
        ('phytopathology', 'Phytopathology'),
        ('family_care', 'Family Care'),
        ('cancer', 'Cancer'),
        ('fitness', 'Fitness & Wellness'),
        ('hair', 'Hair Care'),
        ('skin', 'Skin Care'),
        ('neoplasms', 'Neoplasms'),
        ('women', "Women's Care"),
        ('sleep', 'Sleep Disorders'),
        ('baby', 'Baby Care'),
        ('diabetes', 'Diabetes Care'),
        ('heart', 'Heart Care'),
        ('ortho', 'Orthopedic Care'),
        ('general', 'General Health'),
    ]

    pharmacy = models.ForeignKey(
        PharmacyStore,
        on_delete=models.CASCADE,
        related_name='products'
    )

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)

    name = models.CharField(max_length=300)

    sku = models.CharField(max_length=6, unique=True, editable=False)

    manufacturer = models.CharField(max_length=300, blank=True)

    # ✅ NEW FIELDS
    manufacture_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)

    description = models.TextField(blank=True)
    highlights = models.TextField(blank=True)
    administration_instructions = models.TextField(blank=True)
    applied_for = models.CharField(max_length=500, blank=True)

    price = models.DecimalField(max_digits=10, decimal_places=2)
    original_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    image = models.ImageField(upload_to='pharmacy/products/')

    in_stock = models.BooleanField(default=True)
    stock_quantity = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # ✅ SKU GENERATOR
    def generate_sku(self):
        return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def save(self, *args, **kwargs):
        if not self.sku:
            sku = self.generate_sku()
            while Product.objects.filter(sku=sku).exists():
                sku = self.generate_sku()
            self.sku = sku
        self.in_stock = self.stock_quantity > 0
        super().save(*args, **kwargs)

    # ✅ OPTIONAL: Expiry check
    @property
    def is_expired(self):
        from datetime import date
        return self.expiry_date and self.expiry_date < date.today()
    

    @property
    def discount_percentage(self):
        if self.original_price and self.original_price > self.price:
            return int(((self.original_price - self.price) / self.original_price) * 100)
        return 0

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['-created_at']

class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='pharmacy/products/gallery/')

    def __str__(self):
        return f"{self.product.name} - Image"


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total(self):
        return sum(item.subtotal for item in self.items.all())

    def __str__(self):
        return f"Cart - {self.user.username}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def subtotal(self):
        return self.product.price * self.quantity

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    class Meta:
        unique_together = ['cart', 'product']


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('credit_card', 'Credit Card'),
        ('paypal', 'PayPal'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='pharmacy_orders')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    shipping_address = models.TextField(blank=True)
    order_notes = models.TextField(blank=True)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='credit_card')
    card_name = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_amount(self):
        return sum(item.subtotal for item in self.items.all())

    def __str__(self):
        return f"Order #{self.pk} - {self.user.username}"

    class Meta:
        ordering = ['-created_at']


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=300)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def subtotal(self):
        return self.price * self.quantity

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Supplier(models.Model):
    pharmacy = models.ForeignKey(PharmacyStore, on_delete=models.CASCADE, related_name='suppliers')
    name = models.CharField(max_length=300)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    company = models.CharField(max_length=300, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class Purchase(models.Model):
    pharmacy = models.ForeignKey(PharmacyStore, on_delete=models.CASCADE, related_name='purchases')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='purchases')
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name='purchases')
    quantity = models.PositiveIntegerField(default=1)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    purchase_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_cost(self):
        return self.purchase_price * self.quantity

    def __str__(self):
        return f"{self.product.name} - {self.quantity} units"

    class Meta:
        ordering = ['-purchase_date']


class PharmacyReview(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='pharmacy_reviews')
    pharmacy = models.ForeignKey(PharmacyStore, on_delete=models.CASCADE, related_name='reviews')
    title = models.CharField(max_length=300, blank=True)
    review = models.TextField()
    rating = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.pharmacy.name} ({self.rating}/5)"

    class Meta:
        ordering = ['-created_at']
        unique_together = ['user', 'pharmacy']
