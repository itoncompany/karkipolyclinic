from django.contrib import admin
from .models import (
    PharmacyStore, Product, ProductImage,
    Cart, CartItem, Order, OrderItem, PharmacyReview,
    Supplier, Purchase,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ['subtotal']

    def subtotal(self, obj):
        return obj.subtotal


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['subtotal']

    def subtotal(self, obj):
        return obj.subtotal


@admin.register(PharmacyStore)
class PharmacyStoreAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'location', 'is_open_24hrs', 'home_delivery', 'is_active']
    list_filter = ['is_active', 'is_open_24hrs', 'home_delivery']
    search_fields = ['name', 'location']




@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'sku', 'pharmacy', 'category', 'price', 'original_price', 'in_stock', 'stock_quantity']
    list_filter = ['in_stock', 'is_active', 'category']
    search_fields = ['name', 'sku', 'manufacturer']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [ProductImageInline]


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'total', 'updated_at']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [CartItemInline]

    def total(self, obj):
        return obj.total


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['pk', 'user', 'first_name', 'last_name', 'status', 'payment_method', 'total_amount', 'created_at']
    list_filter = ['status', 'payment_method']
    search_fields = ['user__username', 'first_name', 'last_name', 'email']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [OrderItemInline]

    def total_amount(self, obj):
        return obj.total_amount


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'company', 'phone', 'email', 'pharmacy', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'company', 'phone']


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['product', 'pharmacy', 'supplier', 'quantity', 'purchase_price', 'purchase_date', 'expiry_date']
    list_filter = ['purchase_date', 'pharmacy']
    search_fields = ['product__name', 'supplier__name']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(PharmacyReview)
class PharmacyReviewAdmin(admin.ModelAdmin):
    list_display = ['user', 'pharmacy', 'rating', 'title', 'created_at']
    list_filter = ['rating']
    search_fields = ['user__username', 'pharmacy__name', 'title']
    readonly_fields = ['created_at']
