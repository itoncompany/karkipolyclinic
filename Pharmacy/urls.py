from django.urls import path
from Pharmacy import views

app_name = 'Pharmacy'

urlpatterns = [
    path('home/', views.pharmacy_home, name='pharmacy-home'),
    path('shop/', views.shop_products, name='shop-products'),
    path('dashboard/', views.pharmacy_dashboard, name='pharmacy-dashboard'),

    # Products
    path('products/', views.product, name='products'),
    path('add-product/', views.add_product, name='add-product'),
    path('edit-product/<int:pk>/', views.edit_product, name='edit-product'),
    path('delete-product/<int:pk>/', views.delete_product, name='delete-product'),
    path('expired-product/', views.expired_product, name='expired-product'),
    path('outstocks/', views.outstock, name='outstock-product'),
    path('product/<int:pk>/', views.product_detail, name='product-detail'),

    # Cart
    path('cart/', views.view_cart, name='cart'),
    path('cart/add/<int:pk>/', views.add_to_cart, name='add-to-cart'),
    path('cart/update/<int:item_id>/', views.update_cart_item, name='update-cart-item'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove-from-cart'),
    path('cart/clear/', views.clear_cart, name='clear-cart'),

    # Checkout & Orders
    path('checkout/', views.checkout, name='checkout'),
    path('order-success/<int:pk>/', views.order_success, name='order-success'),

    # Profile & Settings
    path('profile/', views.pharmacy_profile, name='profile'),
    path('settings/', views.pharmacy_settings, name='settings'),
    path('change-password/', views.change_password, name='change-password'),

    # Sales & Orders
    path('sales/', views.sales, name='sales'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<int:pk>/update-status/', views.update_order_status, name='update-order-status'),

    # Purchase
    path('purchase/', views.purchase_list, name='purchase'),
    path('add-purchase/', views.add_purchase, name='add-purchase'),
    path('edit-purchase/<int:pk>/', views.edit_purchase, name='edit-purchase'),
    path('delete-purchase/<int:pk>/', views.delete_purchase, name='delete-purchase'),

    # Supplier
    path('supplier/', views.supplier_list, name='supplier'),
    path('add-supplier/', views.add_supplier, name='add-supplier'),
    path('edit-supplier/<int:pk>/', views.edit_supplier, name='edit-supplier'),
    path('delete-supplier/<int:pk>/', views.delete_supplier, name='delete-supplier'),
]
