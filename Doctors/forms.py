from django import forms
from django.contrib.auth.models import User
from Authentications.models import UserProfile
from Doctors.models import Doctor, Blog


class DoctorUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }


class DoctorUserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['phone', 'profile_image']
        widgets = {
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'profile_image': forms.FileInput(attrs={'class': 'upload'}),
        }


class DoctorProfileForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = [
            'display_name', 'designation', 'gender',
            'date_of_birth', 'bio', 'known_languages', 'address',
            'availability', 'accepting_new_patients',
            'consultation_fee', 'employment_type',
        ]
        widgets = {
            'display_name': forms.TextInput(attrs={'class': 'form-control'}),
            'designation': forms.TextInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(attrs={'class': 'select form-control'}),
            'date_of_birth': forms.DateInput(
                attrs={'class': 'form-control datetimepicker', 'placeholder': 'dd/mm/yyyy'},
                format='%d/%m/%Y',
            ),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'known_languages': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. English, Nepali'}),
            'address': forms.TextInput(attrs={'class': 'form-control'}),
            'availability': forms.Select(attrs={'class': 'select form-control'}),
            'accepting_new_patients': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'consultation_fee': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00'}),
            'employment_type': forms.Select(attrs={'class': 'select form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date_of_birth'].input_formats = ['%d/%m/%Y', '%Y-%m-%d']


class BlogForm(forms.ModelForm):
    class Meta:
        model = Blog
        fields = ['title', 'description', 'image']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Blog Title', 'required': True}),
            'description': forms.Textarea(attrs={'class': 'form-control service-desc', 'rows': 5, 'required': True}),
            'image': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/jpeg, image/png, image/gif'}),
        }
