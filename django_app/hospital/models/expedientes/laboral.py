from datetime import date

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada


class DatosBancarios(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='banco')
    BANCOS_VENEZUELA = [
        ('0102', 'Banco de Venezuela'), ('0175', 'Banco Bicentenario'), ('0163', 'Banco del Tesoro'),
        ('0134', 'Banesco'), ('0105', 'Banco Mercantil'), ('0108', 'Banco Provincial'),
        ('0151', 'Banco Fondo Común'), ('0157', 'Del Sur'), ('0168', 'Bancrecer'),
        ('0172', 'Bancamiga'), ('otro', 'Otro (Especificar)'),
    ]
    banco = models.CharField(max_length=10, choices=BANCOS_VENEZUELA)
    _especificar_banco_encrypted = models.TextField(blank=True, null=True)
    _numero_cuenta_encrypted = models.TextField(blank=True, null=True)
    tipo_cuenta = models.CharField(max_length=20, choices=[('ahorro', 'Ahorro'), ('corriente', 'Corriente')])

    especificar_banco = campo_cifrado("_especificar_banco_encrypted")
    numero_cuenta = campo_cifrado("_numero_cuenta_encrypted")

    def datos_visibles(self):
        datos = []
        banco_display = self.get_banco_display()
        if self.banco == 'otro' and self.especificar_banco:
            banco_display = f"Otro: {self.especificar_banco}"
        datos.append({'label': 'Banco', 'valor': banco_display})
        if self.numero_cuenta:
            datos.append({'label': 'Número de cuenta', 'valor': self.numero_cuenta})
        tipo_cuenta_display = self.get_tipo_cuenta_display()
        datos.append({'label': 'Tipo de cuenta', 'valor': tipo_cuenta_display})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        cta = (self.numero_cuenta or "").strip()
        cta_digits = re.sub(r'[^0-9]', '', cta)
        if cta:
            if len(cta_digits) != 20:
                errors['numero_cuenta'] = ValidationError(f"La cuenta bancaria venezolana debe tener exactamente 20 dígitos numéricos (se recibieron {len(cta_digits)}).")
            elif self.banco and self.banco != 'otro' and not cta_digits.startswith(self.banco):
                errors['numero_cuenta'] = ValidationError(f"El número de cuenta inicia con '{cta_digits[:4]}', no coincide con el banco seleccionado ({self.banco}).")

        if self.banco == 'otro':
            esp = (self.especificar_banco or "").strip()
            if not esp:
                errors['especificar_banco'] = ValidationError("Debe especificar el nombre del banco si seleccionó 'Otro'.")
            elif esp.isdigit():
                errors['especificar_banco'] = ValidationError("El nombre del banco debe contener letras, no únicamente números.")

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class HistorialPagos(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='recibo_pago')
    anio = models.IntegerField(verbose_name="Año", validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    mes = models.IntegerField(verbose_name="Mes", choices=[(i, i) for i in range(1, 13)], validators=[MinValueValidator(1), MaxValueValidator(12)])
    _tipo_pago_encrypted = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(anio__gte=2000) & Q(anio__lte=2100),
                name="chk_historial_pagos_anio_valido"
            ),
            models.CheckConstraint(
                check=Q(mes__gte=1) & Q(mes__lte=12),
                name="chk_historial_pagos_mes_valido"
            )
        ]

    tipo_pago = campo_cifrado("_tipo_pago_encrypted")

    def datos_visibles(self):
        datos = []
        if self.anio:
            datos.append({'label': 'Año', 'valor': self.anio})
        if self.mes:
            datos.append({'label': 'Mes', 'valor': self.mes})
        if self.tipo_pago:
            datos.append({'label': 'Tipo de pago', 'valor': self.tipo_pago})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        if self.anio is not None:
            if self.anio < 2000 or self.anio > 2100:
                errors['anio'] = ValidationError("El año del recibo debe estar entre 2000 y 2100.")
        if self.mes is not None:
            if self.mes < 1 or self.mes > 12:
                errors['mes'] = ValidationError("El mes debe ser un valor válido entre 1 y 12.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class ExperienciaLaboral(models.Model):
    expediente = models.ForeignKey(Expediente, on_delete=models.CASCADE, related_name='experiencia')
    _empresa_encrypted = models.TextField(blank=True, null=True)
    _cargo_encrypted = models.TextField(blank=True, null=True)
    _fecha_inicio_encrypted = models.TextField(blank=True, null=True)
    _fecha_fin_encrypted = models.TextField(blank=True, null=True)

    empresa = campo_cifrado("_empresa_encrypted")
    cargo = campo_cifrado("_cargo_encrypted")
    fecha_inicio = fecha_cifrada("_fecha_inicio_encrypted")
    fecha_fin = fecha_cifrada("_fecha_fin_encrypted")

    def datos_visibles(self):
        datos = []
        if self.empresa:
            datos.append({'label': 'Empresa', 'valor': self.empresa})
        if self.cargo:
            datos.append({'label': 'Cargo', 'valor': self.cargo})
        if self.fecha_inicio:
            datos.append({'label': 'Fecha de inicio', 'valor': self.fecha_inicio.strftime('%d/%m/%Y')})
        if self.fecha_fin:
            datos.append({'label': 'Fecha de fin', 'valor': self.fecha_fin.strftime('%d/%m/%Y')})
        else:
            datos.append({'label': 'Fecha de fin', 'valor': 'Actualidad'})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        emp = (self.empresa or "").strip()
        car = (self.cargo or "").strip()
        if emp:
            if len(emp) > 100:
                errors['empresa'] = ValidationError("El nombre de la empresa no puede superar 100 caracteres.")
            elif emp.isdigit():
                errors['empresa'] = ValidationError("El nombre de la empresa debe contener letras, no solo números.")
        if car:
            if len(car) > 80:
                errors['cargo'] = ValidationError("El cargo no puede superar 80 caracteres.")
            elif car.isdigit():
                errors['cargo'] = ValidationError("El cargo debe contener letras, no solo números.")
        hoy = date.today()
        if self.fecha_inicio:
            if self.fecha_inicio > hoy:
                errors['fecha_inicio'] = ValidationError("La fecha de inicio laboral no puede ser futura.")
            elif self.fecha_inicio.year < 1950:
                errors['fecha_inicio'] = ValidationError("La fecha de inicio no puede ser anterior al año 1950.")

        if self.fecha_fin:
            if self.fecha_fin > hoy:
                errors['fecha_fin'] = ValidationError("La fecha de fin laboral no puede ser futura.")
            elif self.fecha_fin.year < 1950:
                errors['fecha_fin'] = ValidationError("La fecha de fin no puede ser anterior al año 1950.")

        if self.fecha_inicio and self.fecha_fin and self.fecha_inicio > self.fecha_fin:
            errors['fecha_fin'] = ValidationError("La fecha de fin no puede ser anterior a la fecha de inicio.")

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class DatosAdministrativos(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='administrativo')
    tiene_fp020 = models.BooleanField(default=False, verbose_name="¿Tiene formato FP-020?")
    tiene_djp = models.BooleanField(default=False, verbose_name="¿Tiene Declaración Jurada (CGR)?")
    _fecha_toma_posesion_encrypted = models.TextField(blank=True, null=True)

    fecha_toma_posesion = fecha_cifrada("_fecha_toma_posesion_encrypted")

    def datos_visibles(self):
        datos = []
        datos.append({'label': '¿Tiene FP-020?', 'valor': 'Sí' if self.tiene_fp020 else 'No'})
        datos.append({'label': '¿Tiene Declaración Jurada?', 'valor': 'Sí' if self.tiene_djp else 'No'})
        if self.fecha_toma_posesion:
            datos.append({'label': 'Fecha de toma de posesión', 'valor': self.fecha_toma_posesion.strftime('%d/%m/%Y')})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        if self.fecha_toma_posesion:
            hoy = date.today()
            if self.fecha_toma_posesion > hoy:
                errors['fecha_toma_posesion'] = ValidationError("La fecha de toma de posesión no puede ser futura.")
            elif self.fecha_toma_posesion.year < 1950:
                errors['fecha_toma_posesion'] = ValidationError("La fecha de toma de posesión no puede ser anterior a 1950.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class SeguridadSocial(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='seguridad_social')
    _numero_ivss_encrypted = models.TextField(blank=True, null=True)
    _fecha_afiliacion_encrypted = models.TextField(blank=True, null=True)

    numero_ivss = campo_cifrado("_numero_ivss_encrypted")
    fecha_afiliacion = fecha_cifrada("_fecha_afiliacion_encrypted")

    def datos_visibles(self):
        datos = []
        if self.numero_ivss:
            datos.append({'label': 'Número IVSS', 'valor': self.numero_ivss})
        if self.fecha_afiliacion:
            datos.append({'label': 'Fecha de afiliación', 'valor': self.fecha_afiliacion.strftime('%d/%m/%Y')})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        if self.numero_ivss:
            ivss = str(self.numero_ivss).strip()
            if not re.match(r"^\d{6,20}$", ivss):
                errors['numero_ivss'] = ValidationError("El número de afiliación al IVSS debe contener entre 6 y 20 dígitos numéricos.")
        if self.fecha_afiliacion:
            hoy = date.today()
            if self.fecha_afiliacion > hoy:
                errors['fecha_afiliacion'] = ValidationError("La fecha de afiliación al IVSS no puede ser futura.")
            elif self.fecha_afiliacion.year < 1944:
                errors['fecha_afiliacion'] = ValidationError("La fecha de afiliación no puede ser anterior a la creación del IVSS (1944).")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"
