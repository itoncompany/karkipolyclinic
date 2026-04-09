from django.contrib import admin
from django.contrib import messages
from django.shortcuts import redirect

from Accounting.models import BillingLineItem, BillingRecord
from Accounting.utils import accounting_tables_ready


class BillingLineItemInline(admin.TabularInline):
    model = BillingLineItem
    extra = 0


class AccountingTableGuardMixin:
    missing_tables_message = (
        'Accounting tables are not available yet. '
        'Resolve the SQLite disk I/O issue and run migrations to enable billing admin screens.'
    )

    def has_module_permission(self, request):
        return accounting_tables_ready() and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return accounting_tables_ready() and super().has_view_permission(request, obj)

    def changelist_view(self, request, extra_context=None):
        if not accounting_tables_ready():
            self.message_user(request, self.missing_tables_message, level=messages.WARNING)
            return redirect('admin:index')
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(BillingRecord)
class BillingRecordAdmin(AccountingTableGuardMixin, admin.ModelAdmin):
    list_display = [
        'invoice_number',
        'patient',
        'source_type',
        'provider_name',
        'payment_status',
        'total_amount',
        'date',
    ]
    list_filter = ['source_type', 'payment_status', 'date']
    search_fields = [
        'invoice_number',
        'patient__user__first_name',
        'patient__user__last_name',
        'patient_number',
        'reference_number',
    ]
    inlines = [BillingLineItemInline]


@admin.register(BillingLineItem)
class BillingLineItemAdmin(AccountingTableGuardMixin, admin.ModelAdmin):
    list_display = ['billing_record', 'description', 'quantity', 'unit_price', 'line_total']
    search_fields = ['billing_record__invoice_number', 'description']
