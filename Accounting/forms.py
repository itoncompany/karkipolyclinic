from django import forms
from django.forms import inlineformset_factory

from Accounting.models import BillingLineItem, BillingRecord
from Patients.models import Patient


class BillingRecordForm(forms.ModelForm):
    patient = forms.ModelChoiceField(
        queryset=Patient.objects.select_related('user').all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = BillingRecord
        fields = [
            'patient', 'doctor', 'source_type', 'reference_number', 'title',
            'provider_name', 'payment_status', 'date', 'service_date',
            'tax_amount', 'discount_amount', 'notes',
        ]
        widgets = {
            'doctor': forms.Select(attrs={'class': 'form-select'}),
            'source_type': forms.Select(attrs={'class': 'form-select'}),
            'reference_number': forms.TextInput(attrs={'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'provider_name': forms.TextInput(attrs={'class': 'form-control'}),
            'payment_status': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'service_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'tax_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'discount_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class BillingLineItemForm(forms.ModelForm):
    class Meta:
        model = BillingLineItem
        fields = ['category', 'description', 'quantity', 'unit_price']
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }


BillingLineItemFormSet = inlineformset_factory(
    BillingRecord,
    BillingLineItem,
    form=BillingLineItemForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
