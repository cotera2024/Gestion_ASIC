from datetime import date, datetime
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from hospital.nucleo.campos_cifrados import campo_cifrado
from hospital.nucleo.cifrado import calcular_hash_busqueda
from hospital.nucleo.validadores_ve import validar_telefono_ve


class GradoInstruccion(models.Model):
    nombre = models.CharField(max_length=100, unique=True, db_index=True)
    class Meta:
        ordering = ["nombre"]
    def __str__(self):
        return self.nombre


class Cargo(models.Model):
    nombre = models.CharField(max_length=100, unique=True, db_index=True)
    grado = models.ManyToManyField(GradoInstruccion, related_name="cargos", db_index=True)
    sueldo = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                check=Q(sueldo__gte=0) | Q(sueldo__isnull=True),
                name="chk_cargo_sueldo_no_negativo"
            )
        ]
    def __str__(self):
        return self.nombre


class Funciones(models.Model):
    descripcion = models.CharField(max_length=255, unique=True, db_index=True)
    cargo = models.ManyToManyField(Cargo, related_name="funciones", db_index=True)
    class Meta:
        ordering = ["descripcion"]
    def __str__(self):
        return self.descripcion


class Trabajador(models.Model):
    SEXO_CHOICES = [("M", "Masculino"), ("F", "Femenino")]
    TIPO_PERSONAL_CHOICES = [("obrero", "Obrero"), ("empleado", "Empleado"), ("alto nivel", "Alto nivel")]

    sexo = models.CharField(max_length=1, choices=SEXO_CHOICES, default="M")
    fecha_nacimiento = models.DateField(db_index=True)
    edad = models.PositiveIntegerField(validators=[MinValueValidator(0), MaxValueValidator(120)])
    grado_instruccion = models.ForeignKey('GradoInstruccion', on_delete=models.SET_NULL, null=True, blank=True, related_name='trabajadores', db_index=True)
    cargo = models.ForeignKey('Cargo', on_delete=models.SET_NULL, null=True, blank=True, related_name='trabajadores', db_index=True)
    funciones = models.ForeignKey('Funciones', on_delete=models.SET_NULL, null=True, blank=True, related_name='trabajadores', db_index=True)
    codigo = models.CharField(max_length=20, default="CONTRATADO", db_index=True)
    fecha_ingreso = models.DateField(db_index=True)
    años_servicio = models.PositiveIntegerField(validators=[MinValueValidator(0), MaxValueValidator(80)])
    fecha_egreso = models.DateField(null=True, blank=True, db_index=True)
    estatus = models.CharField(max_length=100, default="activo", db_index=True)
    ubicacion_fisica = models.CharField(max_length=100, default="Sede Principal")
    dependencia = models.CharField(max_length=100, default="DRSG")
    centro_votacion = models.CharField(max_length=150, default="Sin asignar")
    tipo_personal = models.CharField(max_length=20, choices=TIPO_PERSONAL_CHOICES, default="obrero", db_index=True)

    perfil_completo = models.BooleanField(default=False, db_index=True)
    porcentaje_datos = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    campos_faltantes = models.JSONField(default=list, blank=True)

    _nombres_encrypted = models.TextField(default="")
    _apellidos_encrypted = models.TextField(default="")
    _cedula_encrypted = models.TextField(default="")
    _direccion_encrypted = models.TextField(blank=True, null=True)
    _telefono_encrypted = models.TextField(blank=True, null=True)
    _correo_encrypted = models.TextField(blank=True, null=True)
    _motivo_egreso_encrypted = models.TextField(blank=True, null=True)
    _serial_carnet_encrypted = models.TextField(blank=True, null=True)
    _codigo_carnet_encrypted = models.TextField(blank=True, null=True)

    _cedula_hash = models.CharField(max_length=64, unique=True, db_index=True)
    _codigo_carnet_hash = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    _serial_carnet_hash = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['estatus', 'fecha_ingreso']),
        ]
        constraints = [
            models.CheckConstraint(
                check=Q(edad__gte=0) & Q(edad__lte=120),
                name="chk_trabajador_edad_valida"
            ),
            models.CheckConstraint(
                check=Q(años_servicio__gte=0) & Q(años_servicio__lte=80),
                name="chk_trabajador_anios_servicio_valido"
            ),
            models.CheckConstraint(
                check=Q(sexo__in=['M', 'F']),
                name="chk_trabajador_sexo"
            ),
            models.CheckConstraint(
                check=Q(tipo_personal__in=['obrero', 'empleado', 'alto nivel']),
                name="chk_trabajador_tipo_personal"
            ),
            models.CheckConstraint(
                check=Q(estatus__in=['activo', 'egresado', 'fallecido', 'jubilado', 'reposo', 'incapacitado', 'suspendido']),
                name="chk_trabajador_estatus"
            ),
            models.CheckConstraint(
                check=Q(porcentaje_datos__gte=0) & Q(porcentaje_datos__lte=100),
                name="chk_trabajador_porcentaje_datos"
            ),
        ]

    nombres = campo_cifrado("_nombres_encrypted")
    apellidos = campo_cifrado("_apellidos_encrypted")
    cedula = campo_cifrado("_cedula_encrypted")
    direccion = campo_cifrado("_direccion_encrypted")
    telefono = campo_cifrado("_telefono_encrypted")
    correo = campo_cifrado("_correo_encrypted")
    motivo_egreso = campo_cifrado("_motivo_egreso_encrypted")
    serial_carnet = campo_cifrado("_serial_carnet_encrypted")
    codigo_carnet = campo_cifrado("_codigo_carnet_encrypted")

    @property
    def es_fijo(self):
        return bool(self.codigo and str(self.codigo).strip().upper() != "CONTRATADO")

    @property
    def es_contratado(self):
        return not self.es_fijo

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        from datetime import date
        import re

        errors = {}

        nom = (self.nombres or "").strip()
        ape = (self.apellidos or "").strip()
        if not nom:
            errors['nombres'] = ValidationError("El nombre es obligatorio.")
        elif len(nom) < 2 or len(nom) > 50 or not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$", nom):
            errors['nombres'] = ValidationError("El nombre solo puede contener letras y espacios (2 a 50 caracteres).")

        if not ape:
            errors['apellidos'] = ValidationError("El apellido es obligatorio.")
        elif len(ape) < 2 or len(ape) > 50 or not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+$", ape):
            errors['apellidos'] = ValidationError("El apellido solo puede contener letras y espacios (2 a 50 caracteres).")

        ced = (self.cedula or "").strip()
        ced = re.sub(r'^[VEve]-?', '', ced).strip()
        ced = re.sub(r'[\.\s]', '', ced)
        if not ced:
            errors['cedula'] = ValidationError("La cédula es obligatoria.")
        elif not ced.isdigit() or len(ced) < 6 or len(ced) > 9:
            errors['cedula'] = ValidationError("La cédula venezolana debe contener únicamente entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")

        cor = (self.correo or "").strip()
        if cor and cor not in ["-", ""]:
            from django.core.validators import validate_email
            if len(cor) > 100:
                errors['correo'] = ValidationError("El correo electrónico no puede superar 100 caracteres.")
            elif not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', cor):
                errors['correo'] = ValidationError("El correo electrónico debe tener un formato válido con dominio (ejemplo: usuario@correo.com).")
            else:
                try:
                    validate_email(cor)
                except ValidationError:
                    errors['correo'] = ValidationError("Ingrese una dirección de correo válida.")

        hoy = date.today()
        if self.fecha_nacimiento:
            fnac = self.fecha_nacimiento
            if fnac > hoy:
                errors['fecha_nacimiento'] = ValidationError("La fecha de nacimiento no puede ser futura.")
            elif (hoy.year - fnac.year - ((hoy.month, hoy.day) < (fnac.month, fnac.day))) < 18:
                errors['fecha_nacimiento'] = ValidationError("El trabajador debe ser mayor de edad (mínimo 18 años cumplidos).")
            elif (hoy.year - fnac.year) > 120:
                errors['fecha_nacimiento'] = ValidationError("La fecha de nacimiento no es válida (supera los 120 años).")

        if self.fecha_ingreso:
            fing = self.fecha_ingreso
            if fing > hoy:
                errors['fecha_ingreso'] = ValidationError("La fecha de ingreso no puede ser futura.")
            if self.fecha_nacimiento and fing <= self.fecha_nacimiento:
                errors['fecha_ingreso'] = ValidationError("La fecha de ingreso debe ser posterior a la fecha de nacimiento.")
            elif self.fecha_nacimiento:
                edad_al_ingreso = (
                    fing.year - self.fecha_nacimiento.year - ((fing.month, fing.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day))
                )
                if edad_al_ingreso < 18:
                    errors['fecha_ingreso'] = ValidationError(f"El trabajador tenía {edad_al_ingreso} años al ingresar. La edad mínima laboral requerida es 18 años.")

        if self.grado_instruccion_id and self.cargo_id:
            if not self.cargo.grado.filter(id=self.grado_instruccion_id).exists():
                errors['cargo'] = ValidationError(f"El cargo '{self.cargo}' no corresponde al grado '{self.grado_instruccion}'.")

        if self.cargo_id and self.funciones_id:
            if not self.funciones.cargo.filter(id=self.cargo_id).exists():
                errors['funciones'] = ValidationError(f"La función '{self.funciones}' no pertenece al cargo '{self.cargo}'.")

        est = (self.estatus or "").strip().lower()
        mot = (self.motivo_egreso or "").strip()
        if est in ['egresado', 'suspendido', 'reposo', 'incapacitado', 'fallecido']:
            if not mot:
                errors['motivo_egreso'] = ValidationError(f"Debe indicar el motivo cuando el estatus del trabajador es '{est}'.")

        tel = (self.telefono or "").strip()
        if tel and tel not in ["-", ""]:
            ok_tel, _, msg_tel = validar_telefono_ve(tel)
            if not ok_tel:
                errors['telefono'] = ValidationError(msg_tel)

        cod_c = (self.codigo_carnet or "").strip()
        ser_c = (self.serial_carnet or "").strip()
        if cod_c and (not cod_c.isdigit() or len(cod_c) != 10):
            errors['codigo_carnet'] = ValidationError("El código de carnet debe tener exactamente 10 dígitos numéricos.")
        if ser_c and (not ser_c.isdigit() or len(ser_c) != 10):
            errors['serial_carnet'] = ValidationError("El serial de carnet debe tener exactamente 10 dígitos numéricos.")

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        hoy = date.today()

        if self.fecha_nacimiento:
            if isinstance(self.fecha_nacimiento, str):
                s_fnac = str(self.fecha_nacimiento).strip()
                parsed_fnac = None
                for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
                    try:
                        parsed_fnac = datetime.strptime(s_fnac, fmt).date()
                        break
                    except (ValueError, TypeError):
                        pass
                if parsed_fnac:
                    self.fecha_nacimiento = parsed_fnac
            if isinstance(self.fecha_nacimiento, date):
                fnac = self.fecha_nacimiento
                calc_edad = hoy.year - fnac.year - ((hoy.month, hoy.day) < (fnac.month, fnac.day))
                self.edad = max(0, min(120, calc_edad))
        if self.edad is None:
            self.edad = 18
        else:
            try:
                self.edad = max(0, min(120, int(self.edad)))
            except (ValueError, TypeError):
                self.edad = 18

        if self.fecha_ingreso:
            if isinstance(self.fecha_ingreso, str):
                s_fing = str(self.fecha_ingreso).strip()
                parsed_fing = None
                for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d'):
                    try:
                        parsed_fing = datetime.strptime(s_fing, fmt).date()
                        break
                    except (ValueError, TypeError):
                        pass
                if parsed_fing:
                    self.fecha_ingreso = parsed_fing
            if isinstance(self.fecha_ingreso, date):
                fing = self.fecha_ingreso
                calc_anios = hoy.year - fing.year - ((hoy.month, hoy.day) < (fing.month, fing.day))
                self.años_servicio = max(0, min(80, calc_anios))
        if self.años_servicio is None:
            self.años_servicio = 0
        else:
            try:
                self.años_servicio = max(0, min(80, int(self.años_servicio)))
            except (ValueError, TypeError):
                self.años_servicio = 0

        s = str(self.sexo or "M").strip().upper()[:1]
        self.sexo = s if s in ["M", "F"] else "M"

        tp = str(self.tipo_personal or "obrero").strip().lower()
        self.tipo_personal = tp if tp in ["obrero", "empleado", "alto nivel"] else "obrero"

        est = str(self.estatus or "activo").strip().lower()
        self.estatus = est if est in ['activo', 'egresado', 'fallecido', 'jubilado', 'reposo', 'incapacitado', 'suspendido'] else 'activo'

        if self.porcentaje_datos is None:
            self.porcentaje_datos = 0
        else:
            try:
                self.porcentaje_datos = max(0, min(100, int(self.porcentaje_datos)))
            except (ValueError, TypeError):
                self.porcentaje_datos = 0

        if not self.codigo or not str(self.codigo).strip():
            self.codigo = "CONTRATADO"
        else:
            self.codigo = str(self.codigo).strip()

        if not self.ubicacion_fisica or not str(self.ubicacion_fisica).strip():
            self.ubicacion_fisica = "Sede Principal"
        else:
            self.ubicacion_fisica = str(self.ubicacion_fisica).strip()

        if not self.dependencia or not str(self.dependencia).strip():
            self.dependencia = "DRSG"
        else:
            self.dependencia = str(self.dependencia).strip()

        if not self.centro_votacion or not str(self.centro_votacion).strip():
            self.centro_votacion = "Sin asignar"
        else:
            self.centro_votacion = str(self.centro_votacion).strip()

        if self.cedula:
            self._cedula_hash = calcular_hash_busqueda(str(self.cedula).strip())
        else:
            self._cedula_hash = None

        val_cod = str(self.codigo_carnet or "").strip()
        if val_cod and val_cod not in ["-", "None"]:
            self._codigo_carnet_hash = calcular_hash_busqueda(val_cod)
        else:
            self._codigo_carnet_hash = None
            self._codigo_carnet_encrypted = None

        val_ser = str(self.serial_carnet or "").strip()
        if val_ser and val_ser not in ["-", "None"]:
            self._serial_carnet_hash = calcular_hash_busqueda(val_ser)
        else:
            self._serial_carnet_hash = None
            self._serial_carnet_encrypted = None

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombres} {self.apellidos} - {self.cedula}"
