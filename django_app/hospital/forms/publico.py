from django import forms

from hospital.nucleo.reglas import limpiar_texto


class ContactusForm(forms.Form):
    Name = forms.CharField(
        max_length=50,
        label="Nombre Completo",
        widget=forms.TextInput(
            attrs={
                "class": "form-control cyber-input",
                "placeholder": "Tu nombre completo",
                "autocomplete": "name",
            }
        ),
    )
    Email = forms.EmailField(
        max_length=100,
        label="Correo Electrónico",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control cyber-input",
                "placeholder": "tu.correo@ejemplo.com",
                "autocomplete": "email",
            }
        ),
    )
    Message = forms.CharField(
        max_length=1000,
        label="Mensaje o Consulta",
        widget=forms.Textarea(
            attrs={
                "class": "form-control cyber-input",
                "rows": 4,
                "placeholder": "Describe tu consulta, solicitud o incidencia...",
                "autocomplete": "off",
            }
        ),
    )
    website_hp = forms.CharField(
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={
                "tabindex": "-1",
                "autocomplete": "off",
                "style": "display:none !important; position:absolute !important; left:-9999px !important;",
            }
        ),
    )

    def clean_Name(self):
        name = self.cleaned_data.get("Name", "")
        return limpiar_texto(
            name,
            minimo=2,
            msg_corto="El nombre debe tener al menos 2 caracteres.",
            maximo=50,
            msg_largo="El nombre no debe superar los 50 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s.'-]+$",
            msg_patron="El nombre contiene caracteres no válidos.",
        )

    def clean_Message(self):
        message = self.cleaned_data.get("Message", "")
        return limpiar_texto(
            message,
            minimo=5,
            msg_corto="El mensaje debe contener al menos 5 caracteres.",
        )

    def clean_website_hp(self):
        hp = self.cleaned_data.get("website_hp")
        if hp:
            raise forms.ValidationError("Actividad sospechosa detectada (Anti-Spam).")
        return hp
