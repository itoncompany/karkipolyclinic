from django.urls import path

from Accounting import views


app_name = 'Accounting'


urlpatterns = [
    # Patient-facing
    path('patient/invoices/', views.patient_invoices, name='patient-invoices'),
    path('patient/invoices/statement/download/', views.download_patient_statement_pdf, name='download-statement'),
    path('invoice/<str:invoice_number>/', views.invoice_detail, name='invoice-detail'),
    path('invoice/<str:invoice_number>/download/', views.download_invoice_pdf, name='download-invoice'),

    # Admin accounting dashboard
    path('dashboard/', views.accounting_dashboard, name='accounting-dashboard'),
    path('billings/', views.billing_list, name='billing-list'),
    path('billings/create/', views.create_billing, name='create-billing'),
    path('billings/<str:invoice_number>/detail/', views.billing_detail_admin, name='billing-detail'),
    path('billings/<str:invoice_number>/edit/', views.edit_billing, name='edit-billing'),
    path('billings/<str:invoice_number>/delete/', views.delete_billing, name='delete-billing'),
    path('billings/<str:invoice_number>/pdf/', views.admin_download_invoice_pdf, name='admin-download-invoice'),
    path('api/chart-data/', views.chart_data_api, name='chart-data-api'),
]
