import re
from datetime import date

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from hospital.models import Cargo, Funciones, GradoInstruccion, Trabajador
from hospital.nucleo.cifrado import obtener_hashes_compatibilidad
from hospital.nucleo.reglas import limpiar_texto
from hospital.nucleo.validadores_ve import validar_telefono_ve


class BuscarTrabajadorForm(forms.Form):
    cedula_codigo = forms.CharField(label="Cédula o Código", required=False, max_length=15)
    nombre_apellido = forms.CharField(label="Nombre o Apellido", required=False, max_length=50)

    def clean_cedula_codigo(self):
        val = self.cleaned_data.get("cedula_codigo", "")
        if val:
            val = val.strip()
            if len(val) > 15:
                raise forms.ValidationError("La cédula o código no puede exceder 15 caracteres.")
            if re.search(r"[<>;'\"{}\(\)=/*]", val):
                raise forms.ValidationError("El campo contiene caracteres no válidos.")
            if not re.match(r"^[a-zA-Z0-9\s-]+$", val):
                raise forms.ValidationError("La cédula o código contiene caracteres no válidos.")
        return val

    def clean_nombre_apellido(self):
        val = self.cleaned_data.get("nombre_apellido", "")
        if val:
            val = val.strip()
            if len(val) > 50:
                raise forms.ValidationError("El nombre o apellido no puede exceder 50 caracteres.")
            if re.search(r"[0-9]", val):
                raise forms.ValidationError("El nombre o apellido no puede contener números.")
            if re.search(r"[<>;'\"{}\(\)=/*_$%#@!&]", val):
                raise forms.ValidationError("El campo contiene caracteres o símbolos no válidos.")
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñ\s.-]+$", val):
                raise forms.ValidationError("El nombre o apellido solo puede contener letras y espacios.")
        return val

    def clean_dependencia(self):
        val = self.cleaned_data.get("dependencia", "")
        if val:
            val = val.strip()
            if len(val) > 100:
                raise forms.ValidationError("La dependencia no puede exceder 100 caracteres.")
            if re.search(r"[<>;'\"{}\(\)=/*]", val):
                raise forms.ValidationError("El campo contiene caracteres no válidos.")
        return val


DEPENDENCIA_CHOICES = [
    ("", "---------"),
    ("DRSG", "DRSG"),
    ("FUNDACION MISION BARRIO ADENTRO", "FUNDACION MISION BARRIO ADENTRO"),
    ("GOBERNACION", "GOBERNACION"),
]
TIPO_PERSONAL_CHOICES = [
    ("alto nivel", "ALTO NIVEL"),
    ("empleado", "EMPLEADO"),
    ("obrero", "OBRERO"),
]
ESTATUS_CHOICES = [
    ("activo", "ACTIVO"),
    ("egresado", "EGRESADO"),
    ("fallecido", "FALLECIDO"),
    ("jubilado", "JUBILADO"),
    ("reposo", "REPOSO"),
    ("incapacitado", "INCAPACITADO"),
    ("suspendido", "SUSPENDIDO"),
]


class TrabajadorForm(forms.ModelForm):
    nombres = forms.CharField(
        max_length=50,
        required=True,
        label='Nombres',
        widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Nombres (solo letras)", "maxlength": "50", "pattern": "[A-Za-zÁÉÍÓÚáéíóúÑñÜü\\s]+", "title": "Solo letras y espacios"})
    )
    apellidos = forms.CharField(
        max_length=50,
        required=True,
        label='Apellidos',
        widget=forms.TextInput(attrs={"class": "form-control input-letters-only", "placeholder": "Apellidos (solo letras)", "maxlength": "50", "pattern": "[A-Za-zÁÉÍÓÚáéíóúÑñÜü\\s]+", "title": "Solo letras y espacios"})
    )
    cedula = forms.CharField(
        max_length=9,
        required=True,
        label='Cédula',
        widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Cédula (6 a 9 dígitos numéricos)", "maxlength": "9", "inputmode": "numeric", "pattern": "[0-9]{6,9}", "title": "Cédula venezolana de 6 a 9 dígitos"})
    )
    direccion = forms.CharField(
        max_length=200,
        required=True,
        label='Dirección',
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Dirección completa de residencia", "maxlength": "200"})
    )

    codigo = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Código institucional (opcional)", "maxlength": "20"})
    )
    telefono = forms.CharField(
        max_length=11,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Teléfono (ej: 04121234567)", "maxlength": "11", "inputmode": "numeric", "pattern": "0[0-9]{10}"})
    )
    correo = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "usuario@correo.com", "maxlength": "100"})
    )
    motivo_egreso = forms.CharField(
        max_length=300,
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Motivo", "maxlength": "300"})
    )
    serial_carnet = forms.CharField(
        max_length=10,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Serial del carnet (10 dígitos)", "maxlength": "10", "inputmode": "numeric", "pattern": "[0-9]{10}"})
    )
    codigo_carnet = forms.CharField(
        max_length=10,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control input-numeric", "placeholder": "Código del carnet (10 dígitos)", "maxlength": "10", "inputmode": "numeric", "pattern": "[0-9]{10}"})
    )

    dependencia = forms.ChoiceField(
        choices=DEPENDENCIA_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )
    tipo_personal = forms.ChoiceField(
        choices=TIPO_PERSONAL_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )
    estatus = forms.ChoiceField(
        choices=ESTATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )

    grado_instruccion = forms.ModelChoiceField(
        queryset=GradoInstruccion.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )
    cargo = forms.ModelChoiceField(
        queryset=Cargo.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )
    funciones = forms.ModelChoiceField(
        queryset=Funciones.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=True
    )

    class Meta:
        model = Trabajador
        fields = [
            'sexo', 'fecha_nacimiento', 'edad', 'grado_instruccion', 'cargo', 'funciones',
            'codigo', 'fecha_ingreso', 'años_servicio', 'estatus', 'ubicacion_fisica',
            'dependencia', 'centro_votacion', 'tipo_personal',
        ]
        widgets = {
            "sexo": forms.Select(attrs={"class": "form-control"}),
            "fecha_nacimiento": forms.DateInput(
                format='%Y-%m-%d',
                attrs={"type": "date", "class": "form-control"}
            ),
            "edad": forms.NumberInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "fecha_ingreso": forms.DateInput(
                format='%Y-%m-%d',
                attrs={"type": "date", "class": "form-control"}
            ),
            "años_servicio": forms.NumberInput(attrs={"class": "form-control", "readonly": "readonly"}),
            "ubicacion_fisica": forms.TextInput(attrs={"class": "form-control", "placeholder": "Ubicación física", "maxlength": "100", "list": "lista_ubicaciones"}),
            "centro_votacion": forms.TextInput(attrs={"class": "form-control", "placeholder": "Centro de votación", "maxlength": "150", "list": "lista_centros_votacion"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoy = date.today()
        try:
            max_nac_fecha = hoy.replace(year=hoy.year - 18)
        except ValueError:
            max_nac_fecha = date(hoy.year - 18, hoy.month, 28)
        max_nac = max_nac_fecha.strftime('%Y-%m-%d')
        min_nac = date(hoy.year - 120, 1, 1).strftime('%Y-%m-%d')
        if 'fecha_nacimiento' in self.fields:
            self.fields['fecha_nacimiento'].widget.attrs.setdefault('max', max_nac)
            self.fields['fecha_nacimiento'].widget.attrs.setdefault('min', min_nac)
        if 'fecha_ingreso' in self.fields:
            self.fields['fecha_ingreso'].widget.attrs.setdefault('max', hoy.strftime('%Y-%m-%d'))
            self.fields['fecha_ingreso'].widget.attrs.setdefault('min', date(hoy.year - 70, 1, 1).strftime('%Y-%m-%d'))
        if 'centro_votacion' in self.fields:
            self.fields['centro_votacion'].required = False
            self.fields['centro_votacion'].widget.attrs['placeholder'] = "Centro de votación"

        if self.instance.pk:
            self.fields['nombres'].initial = self.instance.nombres
            self.fields['apellidos'].initial = self.instance.apellidos
            self.fields['cedula'].initial = self.instance.cedula
            self.fields['direccion'].initial = self.instance.direccion
            self.fields['telefono'].initial = self.instance.telefono
            self.fields['correo'].initial = self.instance.correo
            self.fields['motivo_egreso'].initial = self.instance.motivo_egreso
            self.fields['serial_carnet'].initial = self.instance.serial_carnet
            self.fields['codigo_carnet'].initial = self.instance.codigo_carnet

            labels_motivo = {
                'egresado': ('Motivo de Egreso', 'Escriba la razón del egreso...'),
                'suspendido': ('Motivo de Suspensión', 'Escriba la razón de la suspensión...'),
                'reposo': ('Motivo de Reposo', 'Escriba el diagnóstico o motivo del reposo...'),
                'incapacitado': ('Motivo de Incapacidad', 'Escriba la causa o motivo de la incapacidad...'),
                'fallecido': ('Motivo de Deceso', 'Escriba la causa del deceso...'),
            }
            if self.instance.estatus in labels_motivo:
                lbl, ph = labels_motivo[self.instance.estatus]
                self.fields['motivo_egreso'].label = lbl
                self.fields['motivo_egreso'].widget.attrs['placeholder'] = ph

    def clean_codigo(self):
        codigo = self.cleaned_data.get("codigo")
        if not codigo or codigo.strip() == "":
            return "CONTRATADO"
        codigo = str(codigo).strip()
        if len(codigo) > 20:
            raise ValidationError("El código no puede superar 20 caracteres.")
        if codigo.upper() != "CONTRATADO":
            if not re.match(r"^[A-Za-z0-9\-\_]+$", codigo):
                raise ValidationError("El código institucional solo puede contener letras, números, guiones y guiones bajos.")
            qs = Trabajador.objects.filter(codigo=codigo)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError(f"El código '{codigo}' ya está asignado a otro trabajador.")
        return codigo

    def clean_telefono(self):
        telefono = self.cleaned_data.get("telefono")
        valido, tel_formateado, err_msg = validar_telefono_ve(telefono)
        if not valido:
            raise ValidationError(err_msg)
        return tel_formateado

    def clean_correo(self):
        correo = self.cleaned_data.get("correo")
        if not correo or correo.strip() == "" or correo == "-":
            return "-"
        correo = str(correo).strip()
        if len(correo) > 100:
            raise ValidationError("El correo electrónico no puede superar 100 caracteres.")
        if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', correo):
            raise ValidationError("Ingrese una dirección de correo válida con dominio (ejemplo: usuario@correo.com).")
        try:
            validate_email(correo)
        except ValidationError:
            raise ValidationError("Ingrese una dirección de correo válida.")
        return correo

    def clean_cedula(self):
        cedula = self.cleaned_data.get("cedula")
        if not cedula:
            raise ValidationError("La cédula es obligatoria.")
        cedula = str(cedula).strip()
        cedula = re.sub(r'^[VEve]-?', '', cedula).strip()
        cedula = re.sub(r'[\.\s]', '', cedula)
        if not cedula.isdigit():
            raise ValidationError("La cédula solo debe contener números, sin letras ni símbolos.")
        if len(cedula) < 6 or len(cedula) > 9:
            raise ValidationError("La cédula venezolana debe contener entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")
        cedula_hashes = obtener_hashes_compatibilidad(cedula)
        qs = Trabajador.objects.filter(_cedula_hash__in=cedula_hashes)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Esta cédula ya está registrada.")
        return cedula

    def clean_nombres(self):
        nombres = self.cleaned_data.get("nombres")
        return limpiar_texto(
            nombres,
            msg_vacio="El nombre es obligatorio.",
            minimo=2,
            msg_corto="El nombre debe tener al menos 2 caracteres.",
            maximo=50,
            msg_largo="El nombre no puede exceder 50 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$",
            msg_patron="El nombre solo puede contener letras y espacios, sin números ni símbolos.",
        )

    def clean_apellidos(self):
        apellidos = self.cleaned_data.get("apellidos")
        return limpiar_texto(
            apellidos,
            msg_vacio="El apellido es obligatorio.",
            minimo=2,
            msg_corto="El apellido debe tener al menos 2 caracteres.",
            maximo=50,
            msg_largo="El apellido no puede exceder 50 caracteres.",
            patron=r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$",
            msg_patron="El apellido solo puede contener letras y espacios, sin números ni símbolos.",
        )

    def clean_motivo_egreso(self):
        motivo = self.cleaned_data.get("motivo_egreso", "")
        if motivo:
            motivo = str(motivo).strip()
            if len(motivo) > 300:
                raise ValidationError("El motivo no puede superar 300 caracteres.")
            if motivo.isdigit():
                raise ValidationError("El motivo debe ser una descripción textual, no únicamente números.")
            return motivo
        return ""

    def clean_codigo_carnet(self):
        codigo = self.cleaned_data.get("codigo_carnet")
        if not codigo or str(codigo).strip() in ["", "-"]:
            return None
        codigo = str(codigo).strip()
        if not codigo.isdigit():
            raise ValidationError("El código de carnet solo debe contener números positivos (sin letras ni signos).")
        if len(codigo) != 10:
            raise ValidationError("El código de carnet debe tener exactamente 10 dígitos numéricos.")
        codigo_hashes = obtener_hashes_compatibilidad(codigo)
        qs = Trabajador.objects.filter(_codigo_carnet_hash__in=codigo_hashes)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Este código de carnet ya está registrado.")
        return codigo

    def clean_serial_carnet(self):
        serial = self.cleaned_data.get("serial_carnet")
        if not serial or str(serial).strip() in ["", "-"]:
            return None
        serial = str(serial).strip()
        if not serial.isdigit():
            raise ValidationError("El serial de carnet solo debe contener números positivos (sin letras ni signos).")
        if len(serial) != 10:
            raise ValidationError("El serial de carnet debe tener exactamente 10 dígitos numéricos.")
        serial_hashes = obtener_hashes_compatibilidad(serial)
        qs = Trabajador.objects.filter(_serial_carnet_hash__in=serial_hashes)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Este serial de carnet ya está registrado.")
        return serial

    def clean_direccion(self):
        val = self.cleaned_data.get("direccion", "")
        if not val or not str(val).strip():
            raise ValidationError("La dirección es obligatoria.")
        val = str(val).strip()
        if len(val) < 5:
            raise ValidationError("La dirección debe tener al menos 5 caracteres descriptivos.")
        if len(val) > 200:
            raise ValidationError("La dirección no puede superar 200 caracteres.")
        if val.isdigit():
            raise ValidationError("La dirección debe contener texto descriptivo (calle, sector, casa), no únicamente números.")
        return val

    def clean_centro_votacion(self):
        val = self.cleaned_data.get("centro_votacion", "")
        return limpiar_texto(
            val,
            maximo=150,
            msg_largo="El centro de votación no puede superar 150 caracteres.",
            msg_numeros="El centro de votación debe contener el nombre de la institución electoral, no solo números.",
        ) or "Sin asignar"

    def clean_ubicacion_fisica(self):
        val = self.cleaned_data.get("ubicacion_fisica", "")
        if not val or not str(val).strip():
            raise ValidationError("La ubicación física es obligatoria.")
        val = str(val).strip()
        if len(val) > 100:
            raise ValidationError("La ubicación física no puede superar 100 caracteres.")
        if val.isdigit():
            raise ValidationError("La ubicación física debe indicar el servicio o área asignada, no solo números.")
        return val

    def clean_grado_instruccion(self):
        grado = self.cleaned_data.get("grado_instruccion")
        if not grado:
            raise ValidationError("El Grado de Instrucción es obligatorio.")
        return grado

    def clean_cargo(self):
        cargo = self.cleaned_data.get("cargo")
        if not cargo:
            raise ValidationError("El Cargo es obligatorio.")
        return cargo

    def clean_funciones(self):
        funciones = self.cleaned_data.get("funciones")
        if not funciones:
            raise ValidationError("Las Funciones son obligatorias.")
        return funciones

    def clean(self):
        cleaned_data = super().clean()

        grado = cleaned_data.get("grado_instruccion")
        cargo = cleaned_data.get("cargo")
        funciones = cleaned_data.get("funciones")

        if not grado:
            self.add_error("grado_instruccion", "El Grado de Instrucción es obligatorio.")
        if not cargo:
            self.add_error("cargo", "El Cargo es obligatorio.")
        if not funciones:
            self.add_error("funciones", "Las Funciones son obligatorias.")

        if grado and cargo:
            if not cargo.grado.filter(id=grado.id).exists():
                self.add_error("cargo", f"El cargo '{cargo}' no corresponde al grado '{grado}'.")

        if cargo and funciones:
            if not funciones.cargo.filter(id=cargo.id).exists():
                self.add_error("funciones", f"La función '{funciones}' no pertenece al cargo '{cargo}'.")

        fnac = cleaned_data.get("fecha_nacimiento")
        fing = cleaned_data.get("fecha_ingreso")
        hoy = date.today()

        if fnac:
            if fnac > hoy:
                self.add_error("fecha_nacimiento", "La fecha de nacimiento no puede ser futura.")
            elif (hoy.year - fnac.year) > 120:
                self.add_error("fecha_nacimiento", "La fecha de nacimiento no es válida (supera los 120 años).")
            elif (hoy.year - fnac.year - ((hoy.month, hoy.day) < (fnac.month, fnac.day))) < 18:
                self.add_error("fecha_nacimiento", "El trabajador debe ser mayor de edad (mínimo 18 años cumplidos).")

        if fing:
            if fing > hoy:
                self.add_error("fecha_ingreso", "La fecha de ingreso no puede ser futura.")

        if fnac and fing:
            if fing <= fnac:
                self.add_error("fecha_ingreso", "La fecha de ingreso debe ser posterior a la fecha de nacimiento.")
            else:
                edad_al_ingreso = (
                    fing.year - fnac.year - ((fing.month, fing.day) < (fnac.month, fnac.day))
                )
                if edad_al_ingreso < 18:
                    self.add_error("fecha_ingreso", f"El trabajador tenía {edad_al_ingreso} años al ingresar. La edad mínima laboral requerida es 18 años.")

        estatus = (cleaned_data.get("estatus") or "").strip().lower()
        motivo = (cleaned_data.get("motivo_egreso") or "").strip()
        if estatus in ['egresado', 'suspendido', 'reposo', 'incapacitado', 'fallecido']:
            if not motivo:
                self.add_error("motivo_egreso", f"Debe indicar el motivo cuando el estatus del trabajador es '{estatus}'.")

        if fnac and not self.has_error("fecha_nacimiento"):
            calc_edad = hoy.year - fnac.year - ((hoy.month, hoy.day) < (fnac.month, fnac.day))
            cleaned_data["edad"] = max(0, min(120, calc_edad))
        if fing and not self.has_error("fecha_ingreso"):
            calc_anios = hoy.year - fing.year - ((hoy.month, hoy.day) < (fing.month, fing.day))
            cleaned_data["años_servicio"] = max(0, min(80, calc_anios))

        return cleaned_data

    def _post_clean(self):
        nom = (self.cleaned_data.get('nombres') if hasattr(self, 'cleaned_data') else None) or self.data.get('nombres') or ''
        ape = (self.cleaned_data.get('apellidos') if hasattr(self, 'cleaned_data') else None) or self.data.get('apellidos') or ''
        ced = (self.cleaned_data.get('cedula') if hasattr(self, 'cleaned_data') else None) or self.data.get('cedula') or ''
        dir_val = (self.cleaned_data.get('direccion') if hasattr(self, 'cleaned_data') else None) or self.data.get('direccion') or ''

        if nom:
            self.instance.nombres = nom
        if ape:
            self.instance.apellidos = ape
        if ced:
            self.instance.cedula = ced
        if dir_val:
            self.instance.direccion = dir_val

        if hasattr(self, 'cleaned_data'):
            if 'telefono' in self.cleaned_data:
                self.instance.telefono = self.cleaned_data['telefono'] or ''
            if 'correo' in self.cleaned_data:
                self.instance.correo = self.cleaned_data['correo'] or ''
            if 'motivo_egreso' in self.cleaned_data:
                self.instance.motivo_egreso = self.cleaned_data['motivo_egreso'] or ''
            if 'serial_carnet' in self.cleaned_data:
                self.instance.serial_carnet = self.cleaned_data['serial_carnet'] or ''
            if 'codigo_carnet' in self.cleaned_data:
                self.instance.codigo_carnet = self.cleaned_data['codigo_carnet'] or ''

        fields_with_errors = set(self._errors.keys()) if hasattr(self, '_errors') and self._errors else set()

        super()._post_clean()

        for field in fields_with_errors:
            if field in self._errors and len(self._errors[field]) > 1:
                self._errors[field] = self.error_class([self._errors[field][0]])

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.nombres = self.cleaned_data.get('nombres', '')
        instance.apellidos = self.cleaned_data.get('apellidos', '')
        instance.cedula = self.cleaned_data.get('cedula', '')
        instance.direccion = self.cleaned_data.get('direccion', '')
        instance.telefono = self.cleaned_data.get('telefono', '')
        instance.correo = self.cleaned_data.get('correo', '')
        instance.motivo_egreso = self.cleaned_data.get('motivo_egreso', '')
        instance.serial_carnet = self.cleaned_data.get('serial_carnet', '')
        instance.codigo_carnet = self.cleaned_data.get('codigo_carnet', '')
        instance.grado_instruccion = self.cleaned_data.get('grado_instruccion')
        instance.cargo = self.cleaned_data.get('cargo')
        instance.funciones = self.cleaned_data.get('funciones')

        if "edad" in self.cleaned_data and self.cleaned_data["edad"] is not None:
            instance.edad = self.cleaned_data["edad"]
        if "años_servicio" in self.cleaned_data and self.cleaned_data["años_servicio"] is not None:
            instance.años_servicio = self.cleaned_data["años_servicio"]

        if commit:
            instance.save()
            self.save_m2m()
        return instance
