import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.contrib.auth.models import User
from django.core.validators import validate_email


class AdminSignupForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=50,
        required=True,
        label="Nombre",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Nombre",
            "autocomplete": "off",
            "maxlength": "50"
        })
    )
    last_name = forms.CharField(
        max_length=50,
        required=True,
        label="Apellido",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Apellido",
            "autocomplete": "off",
            "maxlength": "50"
        })
    )
    username = forms.CharField(
        max_length=30,
        required=True,
        label="Usuario",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Nombre de usuario",
            "autocomplete": "off",
            "maxlength": "30"
        })
    )
    email = forms.EmailField(
        max_length=100,
        required=True,
        label="Correo Electrónico",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Correo electrónico",
            "autocomplete": "off",
            "maxlength": "100"
        })
    )
    password = forms.CharField(
        max_length=64,
        required=True,
        label="Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Contraseña segura",
            "autocomplete": "new-password",
            "maxlength": "64"
        })
    )
    confirm_password = forms.CharField(
        max_length=64,
        required=True,
        label="Confirmar Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirmar contraseña",
            "autocomplete": "new-password",
            "maxlength": "64"
        })
    )
    pregunta_1 = forms.ChoiceField(
        choices=[
            ("", "-- Seleccione la primera pregunta secreta --"),
            ("¿Cuál fue el nombre de tu primera mascota?", "¿Cuál fue el nombre de tu primera mascota?"),
            ("¿En qué ciudad o pueblo naciste?", "¿En qué ciudad o pueblo naciste?"),
            ("¿Cuál es el segundo nombre de tu madre?", "¿Cuál es el segundo nombre de tu madre?"),
            ("¿Cuál fue el modelo o marca de tu primer vehículo?", "¿Cuál fue el modelo o marca de tu primer vehículo?"),
            ("¿Cuál era el nombre de tu escuela primaria favorita?", "¿Cuál era el nombre de tu escuela primaria favorita?"),
            ("¿En qué centro de salud u hospital iniciaste tus labores?", "¿En qué centro de salud u hospital iniciaste tus labores?"),
            ("¿Cuál es el nombre de tu libro o autor preferido?", "¿Cuál es el nombre de tu libro o autor preferido?"),
            ("¿Cuál es el nombre de tu mejor amigo(a) de la infancia?", "¿Cuál es el nombre de tu mejor amigo(a) de la infancia?"),
            ("¿A qué lugar fue tu primer viaje inolvidable?", "¿A qué lugar fue tu primer viaje inolvidable?"),
            ("¿Cuál era tu comida o plato favorito durante la niñez?", "¿Cuál era tu comida o plato favorito durante la niñez?"),
            ("¿Cuál es tu especialidad médica o tema de estudio predilecto?", "¿Cuál es tu especialidad médica o tema de estudio predilecto?"),
            ("¿Cuál es el apodo cariñoso con el que te llamaba tu familia?", "¿Cuál es el apodo cariñoso con el que te llamaba tu familia?"),
        ],
        required=True,
        label="Pregunta de Seguridad 1",
        widget=forms.Select(attrs={"class": "form-select", "required": "required"})
    )
    respuesta_1 = forms.CharField(
        max_length=100,
        required=True,
        label="Respuesta Secreta 1",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Tu respuesta a la pregunta 1",
            "autocomplete": "off"
        })
    )
    pregunta_2 = forms.ChoiceField(
        choices=[
            ("", "-- Seleccione la segunda pregunta secreta --"),
            ("¿Cuál fue el nombre de tu primera mascota?", "¿Cuál fue el nombre de tu primera mascota?"),
            ("¿En qué ciudad o pueblo naciste?", "¿En qué ciudad o pueblo naciste?"),
            ("¿Cuál es el segundo nombre de tu madre?", "¿Cuál es el segundo nombre de tu madre?"),
            ("¿Cuál fue el modelo o marca de tu primer vehículo?", "¿Cuál fue el modelo o marca de tu primer vehículo?"),
            ("¿Cuál era el nombre de tu escuela primaria favorita?", "¿Cuál era el nombre de tu escuela primaria favorita?"),
            ("¿En qué centro de salud u hospital iniciaste tus labores?", "¿En qué centro de salud u hospital iniciaste tus labores?"),
            ("¿Cuál es el nombre de tu libro o autor preferido?", "¿Cuál es el nombre de tu libro o autor preferido?"),
            ("¿Cuál es el nombre de tu mejor amigo(a) de la infancia?", "¿Cuál es el nombre de tu mejor amigo(a) de la infancia?"),
            ("¿A qué lugar fue tu primer viaje inolvidable?", "¿A qué lugar fue tu primer viaje inolvidable?"),
            ("¿Cuál era tu comida o plato favorito durante la niñez?", "¿Cuál era tu comida o plato favorito durante la niñez?"),
            ("¿Cuál es tu especialidad médica o tema de estudio predilecto?", "¿Cuál es tu especialidad médica o tema de estudio predilecto?"),
            ("¿Cuál es el apodo cariñoso con el que te llamaba tu familia?", "¿Cuál es el apodo cariñoso con el que te llamaba tu familia?"),
        ],
        required=True,
        label="Pregunta de Seguridad 2",
        widget=forms.Select(attrs={"class": "form-select", "required": "required"})
    )
    respuesta_2 = forms.CharField(
        max_length=100,
        required=True,
        label="Respuesta Secreta 2",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Tu respuesta a la pregunta 2",
            "autocomplete": "off"
        })
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "email", "password"]

    def clean_first_name(self):
        first_name = self.cleaned_data.get("first_name", "").strip()
        if not first_name:
            raise forms.ValidationError("El nombre es obligatorio.")
        if len(first_name) < 2:
            raise forms.ValidationError("El nombre debe tener al menos 2 caracteres.")
        if len(first_name) > 50:
            raise forms.ValidationError("El nombre no puede superar 50 caracteres.")
        if re.search(r"[0-9]", first_name):
            raise forms.ValidationError("El nombre no puede contener números.")
        if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$", first_name):
            raise forms.ValidationError("El nombre solo puede contener letras y espacios, sin números ni caracteres especiales.")
        return first_name

    def clean_last_name(self):
        last_name = self.cleaned_data.get("last_name", "").strip()
        if not last_name:
            raise forms.ValidationError("El apellido es obligatorio.")
        if len(last_name) < 2:
            raise forms.ValidationError("El apellido debe tener al menos 2 caracteres.")
        if len(last_name) > 50:
            raise forms.ValidationError("El apellido no puede superar 50 caracteres.")
        if re.search(r"[0-9]", last_name):
            raise forms.ValidationError("El apellido no puede contener números.")
        if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$", last_name):
            raise forms.ValidationError("El apellido solo puede contener letras y espacios, sin números ni caracteres especiales.")
        return last_name

    def clean_username(self):
        username = self.cleaned_data.get("username", "").strip()
        if not username:
            raise forms.ValidationError("El nombre de usuario es obligatorio.")
        if len(username) < 4:
            raise forms.ValidationError("El usuario debe tener al menos 4 caracteres.")
        if len(username) > 30:
            raise forms.ValidationError("El usuario no puede superar 30 caracteres.")
        if not re.match(r"^[a-zA-Z0-9_.-]+$", username):
            raise forms.ValidationError("El usuario solo puede contener letras, números y los caracteres . _ -")
        qs = User.objects.filter(username__iexact=username)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(f"El usuario '{username}' ya está registrado.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if not email:
            raise forms.ValidationError("El correo electrónico es obligatorio.")
        if len(email) > 100:
            raise forms.ValidationError("El correo electrónico no puede superar 100 caracteres.")
        try:
            validate_email(email)
        except forms.ValidationError:
            raise forms.ValidationError("Ingrese una dirección de correo válida.")
        qs = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Este correo ya está registrado por otro usuario.")
        return email

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if not password:
            raise forms.ValidationError("La contraseña es obligatoria.")
        if len(password) <= 8:
            raise forms.ValidationError("La contraseña debe tener más de 8 caracteres.")
        if len(password) > 64:
            raise forms.ValidationError("La contraseña no puede superar 64 caracteres.")
        if not re.search(r"[A-Z]", password):
            raise forms.ValidationError("La contraseña debe contener al menos una letra mayúscula.")
        if not re.search(r"[#@%&]", password):
            raise forms.ValidationError("La contraseña debe contener al menos un símbolo (#, @, %, &).")
        return password

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", "Las contraseñas no coinciden.")

        p1 = cleaned_data.get("pregunta_1")
        r1 = cleaned_data.get("respuesta_1", "").strip()
        p2 = cleaned_data.get("pregunta_2")
        r2 = cleaned_data.get("respuesta_2", "").strip()

        if p1 and p2 and p1 == p2:
            self.add_error("pregunta_2", "Debe seleccionar dos preguntas de seguridad diferentes.")

        if r1:
            if len(r1) < 3:
                self.add_error("respuesta_1", "La respuesta debe tener al menos 3 caracteres.")
            elif len(r1) > 100:
                self.add_error("respuesta_1", "La respuesta no puede superar 100 caracteres.")

        if r2:
            if len(r2) < 3:
                self.add_error("respuesta_2", "La respuesta debe tener al menos 3 caracteres.")
            elif len(r2) > 100:
                self.add_error("respuesta_2", "La respuesta no puede superar 100 caracteres.")

        if r1 and r2 and r1.lower() == r2.lower():
            self.add_error("respuesta_2", "Las dos respuestas de seguridad no pueden ser idénticas.")

        return cleaned_data


class RecuperarPorLlaveForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        required=True,
        label="Nombre de Usuario",
        widget=forms.TextInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Ingrese su nombre de usuario",
            "autocomplete": "username"
        })
    )
    archivo_key = forms.FileField(
        required=True,
        label="Archivo de recuperación (.key)",
        widget=forms.FileInput(attrs={
            "class": "form-control",
            "accept": ".key,.txt",
            "required": "required"
        })
    )

    def clean_archivo_key(self):
        archivo = self.cleaned_data.get("archivo_key")
        if not archivo:
            raise forms.ValidationError("Debe seleccionar un archivo de recuperación .key válido.")
        if archivo.size > 256 * 1024:
            raise forms.ValidationError("El archivo supera el tamaño máximo permitido (256 KB).")
        return archivo


class RecuperarPorPreguntasIdentificarForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        required=True,
        label="Nombre de Usuario",
        widget=forms.TextInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Ingrese su usuario",
            "autocomplete": "username"
        })
    )


class RecuperarPorPreguntasResponderForm(forms.Form):
    respuesta_1 = forms.CharField(
        max_length=100,
        required=True,
        label="Respuesta a la Pregunta 1",
        widget=forms.TextInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Escriba su respuesta secreta 1",
            "autocomplete": "off"
        })
    )
    respuesta_2 = forms.CharField(
        max_length=100,
        required=True,
        label="Respuesta a la Pregunta 2",
        widget=forms.TextInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Escriba su respuesta secreta 2",
            "autocomplete": "off"
        })
    )


class EstablecerNuevaClaveForm(forms.Form):
    new_password = forms.CharField(
        max_length=64,
        required=True,
        label="Nueva Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Mínimo 9 caracteres, mayúscula y #@%&",
            "autocomplete": "new-password",
            "maxlength": "64"
        })
    )
    confirm_password = forms.CharField(
        max_length=64,
        required=True,
        label="Confirmar Nueva Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control ultra-input",
            "placeholder": "Repita la nueva contraseña",
            "autocomplete": "new-password",
            "maxlength": "64"
        })
    )

    def clean_new_password(self):
        password = self.cleaned_data.get("new_password")
        if not password:
            raise forms.ValidationError("La contraseña es obligatoria.")
        if len(password) <= 8:
            raise forms.ValidationError("La contraseña debe tener más de 8 caracteres.")
        if len(password) > 64:
            raise forms.ValidationError("La contraseña no puede superar 64 caracteres.")
        if not re.search(r"[A-Z]", password):
            raise forms.ValidationError("La contraseña debe contener al menos una letra mayúscula.")
        if not re.search(r"[#@%&]", password):
            raise forms.ValidationError("La contraseña debe contener al menos un símbolo (#, @, %, &).")
        return password

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get("new_password")
        p2 = cleaned_data.get("confirm_password")
        if p1 and p2 and p1 != p2:
            self.add_error("confirm_password", "Las contraseñas no coinciden.")
        return cleaned_data


class AdminLoginForm(AuthenticationForm):
    username = forms.CharField(
        max_length=30,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Nombre de usuario", "maxlength": "30"}
        )
    )
    password = forms.CharField(
        max_length=64,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": "Contraseña", "maxlength": "64"}
        )
    )


class UsernamePasswordResetForm(forms.Form):
    username = forms.CharField(
        max_length=30,
        label="Nombre de usuario",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nombre de usuario", "maxlength": "30"})
    )


class ASICSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ["new_password1", "new_password2"]:
            if field_name in self.fields:
                self.fields[field_name].widget.attrs["maxlength"] = "64"

    def clean_new_password1(self):
        password = self.cleaned_data.get("new_password1")
        if not password:
            raise forms.ValidationError("La contraseña es obligatoria.")
        if len(password) <= 8:
            raise forms.ValidationError("La contraseña debe tener más de 8 caracteres.")
        if len(password) > 64:
            raise forms.ValidationError("La contraseña no puede superar 64 caracteres.")
        if not re.search(r"[A-Z]", password):
            raise forms.ValidationError("La contraseña debe contener al menos una letra mayúscula.")
        if not re.search(r"[#@%&]", password):
            raise forms.ValidationError("La contraseña debe contener al menos un símbolo (#, @, %, &).")
        return password


class ASICPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ["old_password", "new_password1", "new_password2"]:
            if field_name in self.fields:
                self.fields[field_name].widget.attrs["maxlength"] = "64"

    def clean_new_password1(self):
        password = self.cleaned_data.get("new_password1")
        if not password:
            raise forms.ValidationError("La contraseña es obligatoria.")
        if len(password) <= 8:
            raise forms.ValidationError("La contraseña debe tener más de 8 caracteres.")
        if len(password) > 64:
            raise forms.ValidationError("La contraseña no puede superar 64 caracteres.")
        if not re.search(r"[A-Z]", password):
            raise forms.ValidationError("La contraseña debe contener al menos una letra mayúscula.")
        if not re.search(r"[#@%&]", password):
            raise forms.ValidationError("La contraseña debe contener al menos un símbolo (#, @, %, &).")
        return password
