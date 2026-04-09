from django.urls import path
from . import views

app_name = 'Admins'

urlpatterns = [
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('manage/<slug:slug>/', views.management_list, name='management-list'),
    path('manage/<slug:slug>/add/', views.management_create, name='management-create'),
    path('manage/<slug:slug>/<int:pk>/edit/', views.management_edit, name='management-edit'),
    path('manage/<slug:slug>/<int:pk>/delete/', views.management_delete, name='management-delete'),
]
