from django import forms

from hospital.models import ConfiguracionNotificaciones
from hospital.nucleo.reglas import validar_rango


class ConfiguracionNotificacionesForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionNotificaciones
        fields = [
            "jubilacion_activado",
            "jubilacion_cada_dias",
            "jubilacion_previa_activada",
            "jubilacion_anticipacion_meses",

            "reposo_activado",
            "reposo_cada_dias",

            "suspendidos_activado",
            "suspendidos_cada_dias",

            "cumpleanos_activado",
            "backup_notificaciones_activado",
            "seguridad_notificaciones_activado",
        ]

        widgets = {
            "jubilacion_cada_dias": forms.NumberInput(attrs={"min": 1, "max": 365}),
            "jubilacion_anticipacion_meses": forms.Select(attrs={"class": "form-select"}),
            "reposo_cada_dias": forms.NumberInput(attrs={"min": 1, "max": 365}),
            "suspendidos_cada_dias": forms.NumberInput(attrs={"min": 1, "max": 365}),
        }

    def clean_jubilacion_cada_dias(self):
        dias = self.cleaned_data.get("jubilacion_cada_dias")
        return validar_rango(dias, 1, 365, "La frecuencia de días para jubilación debe estar entre 1 y 365.")

    def clean_jubilacion_anticipacion_meses(self):
        meses = self.cleaned_data.get("jubilacion_anticipacion_meses")
        if meses is None:
            raise forms.ValidationError("Debe seleccionar los meses de anticipación.")
        if meses < 1 or meses > 24:
            raise forms.ValidationError("La anticipación para jubilación debe estar entre 1 y 24 meses.")
        return meses

    def clean_reposo_cada_dias(self):
        dias = self.cleaned_data.get("reposo_cada_dias")
        return validar_rango(dias, 1, 365, "La frecuencia de días para reposo debe estar entre 1 y 365.")

    def clean_suspendidos_cada_dias(self):
        dias = self.cleaned_data.get("suspendidos_cada_dias")
        return validar_rango(dias, 1, 365, "La frecuencia de días para suspendidos debe estar entre 1 y 365.")
