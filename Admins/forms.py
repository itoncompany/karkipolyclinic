from functools import lru_cache

from django import forms
from django.forms import modelform_factory
from django.utils import timezone

from Admins.registry import AdminModelConfig


class AdminModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field_name, field in self.fields.items():
            widget = field.widget

            if isinstance(field, forms.DateTimeField):
                widget = forms.DateTimeInput(
                    attrs={"class": "form-control", "type": "datetime-local"},
                    format="%Y-%m-%dT%H:%M",
                )
                field.widget = widget
                value = self.initial.get(field_name) or getattr(self.instance, field_name, None)
                if value:
                    if timezone.is_aware(value):
                        value = timezone.localtime(value)
                    self.initial[field_name] = value.strftime("%Y-%m-%dT%H:%M")
                continue

            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(
                    attrs={"class": "form-control", "type": "date"},
                    format="%Y-%m-%d",
                )
                value = self.initial.get(field_name) or getattr(self.instance, field_name, None)
                if value:
                    self.initial[field_name] = value.strftime("%Y-%m-%d")
                continue

            if isinstance(field, forms.TimeField):
                field.widget = forms.TimeInput(
                    attrs={"class": "form-control", "type": "time"},
                    format="%H:%M",
                )
                value = self.initial.get(field_name) or getattr(self.instance, field_name, None)
                if value:
                    self.initial[field_name] = value.strftime("%H:%M")
                continue

            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
                continue

            if isinstance(widget, forms.SelectMultiple):
                widget.attrs["class"] = "form-select"
                continue

            if isinstance(widget, forms.Select):
                widget.attrs["class"] = "form-select"
                continue

            if isinstance(widget, forms.ClearableFileInput):
                widget.attrs["class"] = "form-control"
                continue

            css_class = "form-control"
            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("rows", 4)
            widget.attrs["class"] = css_class


@lru_cache(maxsize=None)
def build_admin_form_class(config: AdminModelConfig):
    return modelform_factory(
        config.model,
        form=AdminModelForm,
        fields="__all__",
    )
