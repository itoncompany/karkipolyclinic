from django.urls import path
from Laboratory import views

app_name = 'Laboratory'

urlpatterns = [
    path('', views.lab_home, name='lab-home'),
    path('lab/', views.lab_home, name='lab-home-legacy'),
    path('services/', views.lab_services, name='lab-services'),
    path('packages/', views.lab_packages, name='lab-packages'),

    # Cart
    path('cart/', views.lab_cart, name='lab-cart'),
    path('cart/add-test/<int:test_id>/', views.add_test_to_cart, name='add-test-to-cart'),
    path('cart/add-package/<int:package_id>/', views.add_package_to_cart, name='add-package-to-cart'),
    path('cart/remove/<int:item_id>/', views.remove_from_lab_cart, name='remove-from-cart'),
    path('cart/clear/', views.clear_lab_cart, name='clear-cart'),

    # Booking
    path('book/', views.book_tests, name='book-tests'),
    path('my-bookings/', views.my_bookings, name='my-bookings'),
    path('booking/<str:booking_id>/', views.booking_detail, name='booking-detail'),

    # Report
    path('report/<str:booking_id>/', views.view_report, name='view-report'),
    path('report/<str:booking_id>/download/', views.download_report, name='download-report'),
]
