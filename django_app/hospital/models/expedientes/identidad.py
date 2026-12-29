from datetime import date

from django.db import models

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada
from hospital.nucleo.validadores_ve import (
    validar_numero_militar,
    validar_pasaporte_venezolano,
    validar_rif_venezolano,
)


class DocumentoIdentidad(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='identidad')
    TIPO_DOCUMENTO_CHOICES = [("cedula", "Cédula de Identidad"), ("pasaporte", "Pasaporte"), ("rif", "RIF")]
    tipo_documento = models.CharField(max_length=20, choices=TIPO_DOCUMENTO_CHOICES)
    _numero_encrypted = models.TextField(blank=True, null=True)
    _fecha_vencimiento_encrypted = models.TextField(blank=True, null=True)
    archivo_anverso = models.FileField(upload_to='identidad/anverso/', blank=True, null=True)
    archivo_reverso = models.FileField(upload_to='identidad/reverso/', blank=True, null=True)

    numero = campo_cifrado("_numero_encrypted")
    fecha_vencimiento = fecha_cifrada("_fecha_vencimiento_encrypted")

    def datos_visibles(self):
        datos = []
        if self.tipo_documento:
            datos.append({'label': 'Tipo de documento', 'valor': self.get_tipo_documento_display()})
        num = (self.numero or "").strip()
        if not num and self.tipo_documento == 'cedula' and self.expediente and getattr(self.expediente, 'trabajador', None):
            num = getattr(self.expediente.trabajador, 'cedula', "")
        datos.append({'label': 'Número de documento', 'valor': num if num else 'No especificado'})
        if self.fecha_vencimiento:
            datos.append({'label': 'Fecha de vencimiento', 'valor': self.fecha_vencimiento.strftime('%d/%m/%Y')})
        if self.archivo_anverso and hasattr(self.archivo_anverso, 'url'):
            try:
                if self.archivo_anverso.name:
                    datos.append({'label': 'Documento (Anverso)', 'valor': self.archivo_anverso})
            except (OSError, ValueError):
                pass
        if self.archivo_reverso and hasattr(self.archivo_reverso, 'url'):
            try:
                if self.archivo_reverso.name:
                    datos.append({'label': 'Documento (Reverso)', 'valor': self.archivo_reverso})
            except (OSError, ValueError):
                pass
        return datos

    def save(self, *args, **kwargs):
        if self.tipo_documento == 'cedula' and not (self.numero or "").strip():
            if self.expediente and getattr(self.expediente, 'trabajador', None):
                ced = getattr(self.expediente.trabajador, 'cedula', "")
                if ced:
                    self.numero = ced
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        num = (self.numero or "").strip()
        if num:
            if self.tipo_documento == 'rif':
                ok, _, msg = validar_rif_venezolano(num)
                if not ok:
                    errors['numero'] = ValidationError(msg)
            elif self.tipo_documento == 'pasaporte':
                import re
                ok, msg = validar_pasaporte_venezolano(num)
                if not ok and not re.match(r'^[A-Z0-9\-]{6,20}$', num):
                    errors['numero'] = ValidationError(msg)
            elif self.tipo_documento == 'cedula':
                import re
                num_clean = re.sub(r'^[VEve]-?', '', num).strip()
                num_clean = re.sub(r'[\.\s]', '', num_clean)
                num_digits = re.sub(r'[^0-9]', '', num_clean)
                if not num_digits or not num_clean.isdigit() or len(num_digits) < 6 or len(num_digits) > 9:
                    errors['numero'] = ValidationError("La cédula venezolana debe contener entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")

        if self.fecha_vencimiento:
            hoy = date.today()
            if self.fecha_vencimiento.year < 1950:
                errors['fecha_vencimiento'] = ValidationError("La fecha de vencimiento no puede ser anterior al año 1950.")
            elif self.fecha_vencimiento.year > hoy.year + 30:
                errors['fecha_vencimiento'] = ValidationError(f"La fecha de vencimiento no puede ser superior a 30 años en el futuro (máximo año {hoy.year + 30}).")

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class CarnetPatria(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='carnet_patria')
    _codigo_encrypted = models.TextField(blank=True, null=True)
    _serial_encrypted = models.TextField(blank=True, null=True)
    imagen_anverso = models.FileField(upload_to='carnet_patria/anverso/', blank=True, null=True)
    imagen_reverso = models.FileField(upload_to='carnet_patria/reverso/', blank=True, null=True)

    codigo = campo_cifrado("_codigo_encrypted")
    serial = campo_cifrado("_serial_encrypted")

    def datos_visibles(self):
        datos = []
        if self.codigo:
            datos.append({'label': 'Código', 'valor': self.codigo})
        if self.serial:
            datos.append({'label': 'Serial', 'valor': self.serial})
        if self.imagen_anverso and hasattr(self.imagen_anverso, 'url'):
            try:
                if self.imagen_anverso.name:
                    datos.append({'label': 'Carnet (Anverso)', 'valor': self.imagen_anverso})
            except (OSError, ValueError):
                pass
        if self.imagen_reverso and hasattr(self.imagen_reverso, 'url'):
            try:
                if self.imagen_reverso.name:
                    datos.append({'label': 'Carnet (Reverso)', 'valor': self.imagen_reverso})
            except (OSError, ValueError):
                pass
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        cod = (self.codigo or "").strip()
        ser = (self.serial or "").strip()
        if cod and (not cod.isdigit() or len(cod) < 6 or len(cod) > 12):
            errors['codigo'] = ValidationError("El código del Carnet de la Patria debe contener entre 6 y 12 dígitos numéricos (estándar: 10 dígitos).")
        if ser and (not ser.isdigit() or len(ser) < 6 or len(ser) > 12):
            errors['serial'] = ValidationError("El serial del Carnet de la Patria debe contener entre 6 y 12 dígitos numéricos (estándar: 10 dígitos).")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class SituacionMilitar(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='militar')
    _numero_inscripcion_encrypted = models.TextField(blank=True, null=True)
    _circunscripcion_encrypted = models.TextField(blank=True, null=True)

    numero_inscripcion = campo_cifrado("_numero_inscripcion_encrypted")
    circunscripcion = campo_cifrado("_circunscripcion_encrypted")

    def datos_visibles(self):
        datos = []
        if self.numero_inscripcion:
            datos.append({'label': 'Número de inscripción', 'valor': self.numero_inscripcion})
        if self.circunscripcion:
            datos.append({'label': 'Circunscripción', 'valor': self.circunscripcion})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        num = (self.numero_inscripcion or "").strip()
        if num:
            import re
            ok, msg = validar_numero_militar(num)
            if not ok and not re.match(r"^[A-Z0-9\-]{6,25}$", num):
                errors['numero_inscripcion'] = ValidationError(msg)
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"
