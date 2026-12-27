import re

from django import forms


class BuscarConstanciaPublicaForm(forms.Form):
    cedula = forms.CharField(
        label="Cédula de Identidad",
        max_length=12,
        required=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Cédula (solo números, ej: 12345678)",
            "autocomplete": "off",
            "pattern": "[0-9]+",
            "inputmode": "numeric"
        })
    )

    def clean_cedula(self):
        val = self.cleaned_data.get("cedula", "")
        digitos = re.sub(r"[^0-9]", "", str(val))
        if not digitos or len(digitos) < 5 or len(digitos) > 10:
            raise forms.ValidationError("Ingrese un número de cédula válido (entre 5 y 10 dígitos numéricos).")
        return digitos
