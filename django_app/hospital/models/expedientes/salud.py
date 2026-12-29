from datetime import date

from django.db import models

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada


class SaludPerfil(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='salud')
    _tipo_sangre_encrypted = models.TextField(blank=True, null=True)
    _alergias_encrypted = models.TextField(blank=True, null=True)
    _patologias_cronicas_encrypted = models.TextField(blank=True, null=True)
    vacuna_tarjeta_anverso = models.FileField(upload_to='vacunas/anverso/', blank=True, null=True)
    vacuna_tarjeta_reverso = models.FileField(upload_to='vacunas/reverso/', blank=True, null=True)
    apto_psicologico = models.BooleanField(default=False, verbose_name="¿Posee Certificado Salud Mental?")

    tipo_sangre = campo_cifrado("_tipo_sangre_encrypted")
    alergias = campo_cifrado("_alergias_encrypted")
    patologias_cronicas = campo_cifrado("_patologias_cronicas_encrypted")

    def datos_visibles(self):
        datos = []
        if self.tipo_sangre:
            datos.append({'label': 'Tipo de sangre', 'valor': self.tipo_sangre})
        if self.alergias:
            datos.append({'label': 'Alergias', 'valor': self.alergias})
        if self.patologias_cronicas:
            datos.append({'label': 'Patologías crónicas', 'valor': self.patologias_cronicas})
        datos.append({'label': 'Certificado de salud mental', 'valor': 'Sí' if self.apto_psicologico else 'No'})
        if self.vacuna_tarjeta_anverso and hasattr(self.vacuna_tarjeta_anverso, 'url'):
            try:
                if self.vacuna_tarjeta_anverso.name:
                    datos.append({'label': 'Tarjeta Vacuna (Anverso)', 'valor': self.vacuna_tarjeta_anverso})
            except (OSError, ValueError):
                pass
        if self.vacuna_tarjeta_reverso and hasattr(self.vacuna_tarjeta_reverso, 'url'):
            try:
                if self.vacuna_tarjeta_reverso.name:
                    datos.append({'label': 'Tarjeta Vacuna (Reverso)', 'valor': self.vacuna_tarjeta_reverso})
            except (OSError, ValueError):
                pass
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        if self.tipo_sangre:
            valid_sangre = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
            if self.tipo_sangre.strip().upper() not in valid_sangre:
                errors['tipo_sangre'] = ValidationError(f"Tipo de sangre no válido. Opciones permitidas: {', '.join(valid_sangre)}")
        if self.alergias and len(str(self.alergias).strip()) > 300:
            errors['alergias'] = ValidationError("La descripción de alergias no debe exceder los 300 caracteres.")
        if self.patologias_cronicas and len(str(self.patologias_cronicas).strip()) > 300:
            errors['patologias_cronicas'] = ValidationError("La descripción de patologías crónicas no debe exceder los 300 caracteres.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class BioseguridadSalud(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='bioseguridad')
    TIPO_DOC_CHOICES = [
        ("salud_vigente", "Certificado de Salud Integral Vigente"),
        ("manipulacion_alimentos", "Certificado de Manipulación de Alimentos"),
        ("inmunizacion_serologia", "Constancia de Serología / Inmunización"),
        ("dosimetria_radiaciones", "Control Dosimétrico / Protección Radiológica"),
        ("evaluacion_inpsasel", "Evaluación Ocupacional (Periódica / INPSASEL)"),
        ("bioseguridad_lab", "Certificación Bioseguridad Hospitalaria / Laboratorio"),
        ("otro", "Otro Requisito de Bioseguridad"),
    ]
    tipo_documento = models.CharField(max_length=40, choices=TIPO_DOC_CHOICES, default="salud_vigente")
    _especificar_tipo_encrypted = models.TextField(blank=True, null=True)
    _institucion_emisora_encrypted = models.TextField(blank=True, null=True)
    _nro_registro_encrypted = models.TextField(blank=True, null=True)
    _fecha_emision_encrypted = models.TextField(blank=True, null=True)
    _fecha_vencimiento_encrypted = models.TextField(blank=True, null=True)
    apto_laboral = models.BooleanField(default=True, verbose_name="¿Aptitud Laboral / Bioseguridad Certificada?")

    especificar_tipo = campo_cifrado("_especificar_tipo_encrypted")
    institucion_emisora = campo_cifrado("_institucion_emisora_encrypted")
    nro_registro = campo_cifrado("_nro_registro_encrypted")
    fecha_emision = fecha_cifrada("_fecha_emision_encrypted")
    fecha_vencimiento = fecha_cifrada("_fecha_vencimiento_encrypted")

    def __str__(self):
        return f"{self.get_tipo_documento_display()}"

    def datos_visibles(self):
        datos = []
        tipo_lbl = self.get_tipo_documento_display()
        if self.tipo_documento == 'otro' and self.especificar_tipo:
            tipo_lbl = f"Otro: {self.especificar_tipo}"
        datos.append({'label': 'Tipo de requisito', 'valor': tipo_lbl})
        if self.institucion_emisora:
            datos.append({'label': 'Institución emisora', 'valor': self.institucion_emisora})
        if self.nro_registro:
            datos.append({'label': 'Nº de registro / certificado', 'valor': self.nro_registro})
        if self.fecha_emision:
            datos.append({'label': 'Fecha de emisión', 'valor': self.fecha_emision.strftime('%d/%m/%Y')})
        if self.fecha_vencimiento:
            datos.append({'label': 'Fecha de vencimiento', 'valor': self.fecha_vencimiento.strftime('%d/%m/%Y')})
        datos.append({'label': 'Condición de aptitud', 'valor': 'Apto / Conforme' if self.apto_laboral else 'Pendiente / No Apto'})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        if self.tipo_documento == 'otro':
            esp = (self.especificar_tipo or "").strip()
            if not esp:
                errors['especificar_tipo'] = ValidationError("Debe especificar el tipo de requisito de bioseguridad.")
            elif len(esp) < 3 or len(esp) > 100:
                errors['especificar_tipo'] = ValidationError("La especificación debe tener entre 3 y 100 caracteres.")
        inst = (self.institucion_emisora or "").strip()
        if inst:
            if inst.isdigit():
                errors['institucion_emisora'] = ValidationError("La institución emisora debe contener letras o nombres de entidad.")
            elif len(inst) > 120:
                errors['institucion_emisora'] = ValidationError("La institución emisora no puede exceder 120 caracteres.")
        nro = (self.nro_registro or "").strip()
        if nro:
            if not re.match(r"^[A-Za-z0-9\-\.\/\s]+$", nro):
                errors['nro_registro'] = ValidationError("El número de registro contiene caracteres inválidos.")
            elif len(nro) > 40:
                errors['nro_registro'] = ValidationError("El número de registro no puede exceder 40 caracteres.")
        if self.fecha_emision:
            hoy = date.today()
            if self.fecha_emision > hoy:
                errors['fecha_emision'] = ValidationError("La fecha de emisión no puede ser futura.")
            elif self.fecha_emision.year < 1980:
                errors['fecha_emision'] = ValidationError("La fecha de emisión no puede ser anterior a 1980.")
        if self.fecha_vencimiento and self.fecha_emision:
            if self.fecha_vencimiento < self.fecha_emision:
                errors['fecha_vencimiento'] = ValidationError("La fecha de vencimiento no puede ser anterior a la fecha de emisión.")
        if errors:
            raise ValidationError(errors)
