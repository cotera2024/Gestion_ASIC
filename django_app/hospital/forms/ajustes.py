import os
import re
from decimal import Decimal

from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from hospital.forms.base import TopesDeTextoMixin
from hospital.models import Cargo, ConfiguracionPlantel, Funciones, GradoInstruccion, PreferenciasUsuario
from hospital.nucleo.reglas import limpiar_texto
from hospital.servicios.personalizacion import preparar_imagen_de_fondo
from hospital.validacion_archivos import validar_contenido_archivo


class ConfiguracionPlantelForm(TopesDeTextoMixin, forms.ModelForm):
    TOPES = {"direccion": 500}
    class Meta:
        model = ConfiguracionPlantel
        fields = "__all__"
        exclude = ("sello", "foto_plantel", "sueldo")

        labels = {
            "nombre_plantel": "Nombre Institucional",
            "rif": "RIF Institucional",
            "direccion": "Dirección Fiscal",
            "municipio": "Municipio",
            "parroquia": "Parroquia",
            "estado": "Estado",
            "director_nombre": "Nombre 1era firma",
            "director_cargo": "Cargo 1era firma",
            "director_cedula": "Cédula 1era firma",
            "talento_nombre": "Nombre 2da firma",
            "talento_cargo": "Cargo 2da firma",
            "talento_cedula": "Cédula 2da firma",
            "logo_izq": "Logo Izquierdo",
            "logo_centro": "Logo Central",
            "logo_der": "Logo Derecho",
            "pie_texto": "Texto Pie de Página",
        }

    def clean_rif(self):
        rif = self.cleaned_data.get("rif", "")
        if rif:
            rif = str(rif).strip().upper()
            if len(rif) > 50:
                raise forms.ValidationError("El RIF no puede superar 50 caracteres.")
            if re.search(r"[<>;'\"{}\(\)=/*]", rif):
                raise forms.ValidationError("El RIF contiene caracteres no válidos.")
        return rif

    def clean_sueldo(self):
        sueldo = self.cleaned_data.get("sueldo")
        if sueldo is not None:
            if sueldo < 0:
                raise forms.ValidationError("El sueldo no puede ser un valor negativo.")
            if sueldo.as_tuple().exponent < -2:
                raise forms.ValidationError("El sueldo no puede tener más de 2 cifras decimales.")
            if sueldo > Decimal("9999999999.99"):
                raise forms.ValidationError("El sueldo excede el valor máximo permitido.")
        return sueldo

    def clean_director_cedula(self):
        cedula = self.cleaned_data.get("director_cedula", "")
        if cedula:
            cedula_raw = str(cedula).strip()
            cleaned = re.sub(r'^[VvEeJjGg]-?', '', cedula_raw).replace('.', '').replace(' ', '').replace('-', '')
            if not cleaned.isdigit():
                raise forms.ValidationError("La cédula de la 1era firma debe contener un número válido (ej. 12345678 o V-12345678).")
            if len(cleaned) < 5 or len(cleaned) > 10:
                raise forms.ValidationError("La cédula de la 1era firma debe tener entre 5 y 10 dígitos numéricos.")
            return cleaned
        return cedula

    def clean_talento_cedula(self):
        cedula = self.cleaned_data.get("talento_cedula", "")
        if cedula:
            cedula_raw = str(cedula).strip()
            cleaned = re.sub(r'^[VvEeJjGg]-?', '', cedula_raw).replace('.', '').replace(' ', '').replace('-', '')
            if not cleaned.isdigit():
                raise forms.ValidationError("La cédula de la 2da firma debe contener un número válido (ej. 12345678 o V-12345678).")
            if len(cleaned) < 5 or len(cleaned) > 10:
                raise forms.ValidationError("La cédula de la 2da firma debe tener entre 5 y 10 dígitos numéricos.")
            return cleaned
        return cedula

    def clean_director_nombre(self):
        nombre = self.cleaned_data.get("director_nombre", "")
        return limpiar_texto(
            nombre,
            minimo=2,
            msg_corto="El nombre de la 1era firma debe tener al menos 2 caracteres.",
            maximo=60,
            msg_largo="El nombre de la 1era firma no puede superar 60 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s\.\-]+$",
            msg_patron="El nombre de la 1era firma solo puede contener letras, espacios, puntos o guiones.",
        )

    def clean_talento_nombre(self):
        nombre = self.cleaned_data.get("talento_nombre", "")
        return limpiar_texto(
            nombre,
            minimo=2,
            msg_corto="El nombre de la 2da firma debe tener al menos 2 caracteres.",
            maximo=60,
            msg_largo="El nombre de la 2da firma no puede superar 60 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s\.\-]+$",
            msg_patron="El nombre de la 2da firma solo puede contener letras, espacios, puntos o guiones.",
        )

    def clean_director_cargo(self):
        cargo = self.cleaned_data.get("director_cargo", "")
        return limpiar_texto(
            cargo,
            minimo=2,
            msg_corto="El cargo de la 1era firma debe tener al menos 2 caracteres.",
            maximo=80,
            msg_largo="El cargo de la 1era firma no puede superar 80 caracteres.",
        )

    def clean_talento_cargo(self):
        cargo = self.cleaned_data.get("talento_cargo", "")
        return limpiar_texto(
            cargo,
            minimo=2,
            msg_corto="El cargo de la 2da firma debe tener al menos 2 caracteres.",
            maximo=80,
            msg_largo="El cargo de la 2da firma no puede superar 80 caracteres.",
        )

    def _validar_archivo_imagen(self, field_name, label_nombre):
        archivo = self.cleaned_data.get(field_name)
        if archivo and hasattr(archivo, 'size'):
            if archivo.size > 8 * 1024 * 1024:
                raise forms.ValidationError(f"El archivo para {label_nombre} no debe superar los 8 MB.")
            ext = os.path.splitext(archivo.name)[1].lower()
            if ext not in ['.jpg', '.jpeg', '.png', '.webp', '.avif', '.ico']:
                raise forms.ValidationError(f"Formato no admitido en {label_nombre}. Use JPG, PNG, WEBP o AVIF.")
            validar_contenido_archivo(archivo, f"El archivo para {label_nombre}")
        return archivo

    def clean_logo_izq(self):
        return self._validar_archivo_imagen("logo_izq", "Logo Izquierdo")

    def clean_logo_centro(self):
        return self._validar_archivo_imagen("logo_centro", "Logo Central")

    def clean_logo_der(self):
        return self._validar_archivo_imagen("logo_der", "Logo Derecho")


class CrearSupervisorForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=50,
        required=True,
        label="Nombre",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Nombre del supervisor",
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
            "placeholder": "Apellido del supervisor",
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
            "placeholder": "Ej: supervisor_01",
            "autocomplete": "off",
            "maxlength": "30"
        })
    )
    password = forms.CharField(
        max_length=64,
        required=True,
        label="Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Contraseña segura",
            "maxlength": "64"
        })
    )
    confirm_password = forms.CharField(
        max_length=64,
        required=True,
        label="Confirmar Contraseña",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirme la contraseña",
            "maxlength": "64"
        })
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "username", "password"]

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
            raise forms.ValidationError("El nombre solo puede contener letras y espacios.")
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
            raise forms.ValidationError("El apellido solo puede contener letras y espacios.")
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
        return cleaned_data


class GradoInstruccionForm(forms.ModelForm):
    class Meta:
        model = GradoInstruccion
        fields = ["nombre"]

    def clean_nombre(self):
        nombre = self.cleaned_data.get("nombre", "")
        return limpiar_texto(
            nombre,
            msg_vacio="El nombre del grado no puede estar vacío.",
        )


class CargoForm(forms.ModelForm):
    grado = forms.ModelMultipleChoiceField(
        queryset=GradoInstruccion.objects.all(),
        widget=forms.SelectMultiple(attrs={"class": "form-select"}),
        required=True,
        error_messages={"required": "Debe asociar el cargo a al menos un grado de instrucción."},
        label="Grados asociados",
    )

    class Meta:
        model = Cargo
        fields = ["nombre", "grado"]

    def clean_nombre(self):
        nombre = self.cleaned_data.get("nombre", "")
        return limpiar_texto(
            nombre,
            msg_vacio="El nombre del cargo no puede estar vacío.",
        )

    def clean_grado(self):
        grados = self.cleaned_data.get("grado")
        grados_limpios = [g for g in grados if g] if grados else []
        if not grados_limpios:
            raise forms.ValidationError("Debe asociar el cargo a al menos un grado de instrucción.")
        return grados_limpios


class FuncionesForm(forms.ModelForm):
    cargo = forms.ModelMultipleChoiceField(
        queryset=Cargo.objects.all(),
        widget=forms.SelectMultiple(attrs={"class": "form-select"}),
        required=True,
        error_messages={"required": "Debe asociar la función a al menos un cargo."},
        label="Cargos asociados",
    )

    class Meta:
        model = Funciones
        fields = ["descripcion", "cargo"]

    def clean_descripcion(self):
        desc = self.cleaned_data.get("descripcion", "")
        return limpiar_texto(
            desc,
            msg_vacio="La descripción de la función no puede estar vacía.",
        )

    def clean_cargo(self):
        cargos = self.cleaned_data.get("cargo")
        cargos_limpios = [c for c in cargos if c] if cargos else []
        if not cargos_limpios:
            raise forms.ValidationError("Debe asociar la función a al menos un cargo.")
        return cargos_limpios


class ClientSettingsIAForm(TopesDeTextoMixin, forms.Form):
    TOPES = {"ia_model": 100, "api_key": 512}
    endpoint = forms.URLField(
        required=True,
        label="Dirección del proveedor de IA",
        help_text="Se completa al elegir un proveedor arriba.",
    )
    ia_model = forms.CharField(required=False, label="Modelo de IA")
    api_key = forms.CharField(
        widget=forms.PasswordInput(render_value=False),
        required=False,
        label="Clave de la IA",
    )


class ClientSettingsCorreoForm(TopesDeTextoMixin, forms.Form):
    TOPES = {"smtp_password": 128, "receiving_users": 1000}
    smtp_email = forms.EmailField(required=True, label="Correo remitente")
    smtp_password = forms.CharField(
        widget=forms.PasswordInput(render_value=False),
        required=False,
        label="Contraseña de aplicación",
    )
    receiving_users = forms.CharField(
        required=False,
        label="Correos que reciben los avisos (separados por comas)",
        help_text="Ej: admin@ejemplo.com, soporte@ejemplo.com",
    )

    def clean_receiving_users(self):
        valor = self.cleaned_data.get("receiving_users", "")
        for correo in (c.strip() for c in valor.split(",")):
            if correo:
                try:
                    validate_email(correo)
                except ValidationError:
                    raise ValidationError(f"'{correo}' no es un correo válido.")
        return valor


class PreferenciasUsuarioForm(forms.ModelForm):
    class Meta:
        model = PreferenciasUsuario
        fields = (
            "modo",
            "paleta",
            "distribucion",
            "distribucion_movil",
            "esquinas",
            "escala_texto",
            "alto_contraste",
            "pantalla_inicio",
            "sonido",
            "reducir_animaciones",
        )

    def __init__(self, *args, es_admin=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.es_admin = es_admin
        for campo in ("esquinas", "escala_texto", "pantalla_inicio"):
            self.fields[campo].required = False

    def clean_esquinas(self):
        valor = self.cleaned_data.get("esquinas")
        return valor or getattr(self.instance, "esquinas", "estandar") or "estandar"

    def clean_escala_texto(self):
        valor = self.cleaned_data.get("escala_texto")
        return valor or getattr(self.instance, "escala_texto", "normal") or "normal"

    def clean_pantalla_inicio(self):
        valor = self.cleaned_data.get("pantalla_inicio")
        if not valor:
            return getattr(self.instance, "pantalla_inicio", "admin-dashboard") or "admin-dashboard"
        if not self.es_admin and valor in PreferenciasUsuario.PANTALLAS_SOLO_ADMIN:
            raise ValidationError("Esta pantalla de inicio solo está disponible para administradores.")
        return valor


class ImagenDeFondoForm(forms.Form):

    imagen = forms.FileField(required=False)
    restaurar = forms.BooleanField(required=False)

    def __init__(self, *args, es_movil=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.es_movil = es_movil

    def clean(self):
        datos = super().clean()
        imagen, restaurar = datos.get("imagen"), datos.get("restaurar")
        if bool(imagen) == bool(restaurar):
            raise ValidationError("Elija una imagen o vuelva a la predeterminada.")
        if imagen:
            datos["imagen"] = preparar_imagen_de_fondo(imagen, es_movil=self.es_movil)
        return datos
