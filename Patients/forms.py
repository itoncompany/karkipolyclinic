from django import forms
from django.contrib.auth.models import User
from Authentications.models import UserProfile
from Patients.models import Patient


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['phone', 'profile_image']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'profile_image': forms.FileInput(attrs={'class': 'upload'}),
        }


class PatientProfileForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = [
            'gender', 'date_of_birth', 'blood_type',
            'address', 'city', 'state', 'country',
        ]
        widgets = {
            'gender': forms.Select(attrs={'class': 'select form-control'}),
            'date_of_birth': forms.DateInput(
                attrs={'class': 'form-control datetimepicker', 'placeholder': 'dd/mm/yyyy'},
                format='%d/%m/%Y',
            ),
            'blood_type': forms.Select(attrs={'class': 'select form-control'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date_of_birth'].input_formats = ['%d/%m/%Y', '%Y-%m-%d']
