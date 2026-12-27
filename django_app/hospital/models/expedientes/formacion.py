from datetime import date

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada


class InfoAcademica(models.Model):
    expediente = models.ForeignKey(Expediente, on_delete=models.CASCADE, related_name='academica')
    _institucion_encrypted = models.TextField(blank=True, null=True)
    _titulo_obtenido_encrypted = models.TextField(blank=True, null=True)
    _fecha_graduacion_encrypted = models.TextField(blank=True, null=True)

    institucion = campo_cifrado("_institucion_encrypted")
    titulo_obtenido = campo_cifrado("_titulo_obtenido_encrypted")
    fecha_graduacion = fecha_cifrada("_fecha_graduacion_encrypted")

    def datos_visibles(self):
        datos = []
        if self.institucion:
            datos.append({'label': 'Institución', 'valor': self.institucion})
        if self.titulo_obtenido:
            datos.append({'label': 'Título obtenido', 'valor': self.titulo_obtenido})
        if self.fecha_graduacion:
            datos.append({'label': 'Fecha de graduación', 'valor': self.fecha_graduacion.strftime('%d/%m/%Y')})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        inst = (self.institucion or "").strip()
        tit = (self.titulo_obtenido or "").strip()
        if inst:
            if len(inst) > 100:
                errors['institucion'] = ValidationError("El nombre de la institución no puede superar 100 caracteres.")
            elif inst.isdigit():
                errors['institucion'] = ValidationError("El nombre de la institución debe contener letras, no solo números.")
        if tit:
            if len(tit) > 100:
                errors['titulo_obtenido'] = ValidationError("El título obtenido no puede superar 100 caracteres.")
            elif tit.isdigit():
                errors['titulo_obtenido'] = ValidationError("El título obtenido debe contener letras, no solo números.")
        if self.fecha_graduacion:
            hoy = date.today()
            if self.fecha_graduacion > hoy:
                errors['fecha_graduacion'] = ValidationError("La fecha de graduación no puede ser posterior a hoy.")
            elif self.fecha_graduacion.year < 1940:
                errors['fecha_graduacion'] = ValidationError("La fecha de graduación no puede ser anterior a 1940.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class EstatusLegalProfesional(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='legal_profesional')
    _matricula_mpps_encrypted = models.TextField(blank=True, null=True)
    _colegio_profesional_encrypted = models.TextField(blank=True, null=True)
    _nro_colegiado_encrypted = models.TextField(blank=True, null=True)
    cumple_articulo_8 = models.BooleanField(default=False, verbose_name="¿Cumplió Artículo 8?")
    _fecha_carta_conducta_encrypted = models.TextField(blank=True, null=True)
    _codigo_antecedentes_encrypted = models.TextField(blank=True, null=True)

    matricula_mpps = campo_cifrado("_matricula_mpps_encrypted")
    colegio_profesional = campo_cifrado("_colegio_profesional_encrypted")
    nro_colegiado = campo_cifrado("_nro_colegiado_encrypted")
    fecha_carta_conducta = fecha_cifrada("_fecha_carta_conducta_encrypted")
    codigo_antecedentes = campo_cifrado("_codigo_antecedentes_encrypted")

    def datos_visibles(self):
        datos = []
        if self.matricula_mpps:
            datos.append({'label': 'Matrícula MPPS', 'valor': self.matricula_mpps})
        if self.colegio_profesional:
            datos.append({'label': 'Colegio profesional', 'valor': self.colegio_profesional})
        if self.nro_colegiado:
            datos.append({'label': 'Número de colegiado', 'valor': self.nro_colegiado})
        datos.append({'label': '¿Cumple artículo 8?', 'valor': 'Sí' if self.cumple_articulo_8 else 'No'})
        if self.fecha_carta_conducta:
            datos.append({'label': 'Fecha carta de conducta', 'valor': self.fecha_carta_conducta.strftime('%d/%m/%Y')})
        if self.codigo_antecedentes:
            datos.append({'label': 'Código de antecedentes', 'valor': self.codigo_antecedentes})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        mat = (self.matricula_mpps or "").strip().upper()
        col = (self.nro_colegiado or "").strip().upper()
        cp = (self.colegio_profesional or "").strip()
        if cp:
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\,\-]+$", cp) or cp.isdigit():
                errors['colegio_profesional'] = ValidationError("El colegio profesional solo debe contener letras y espacios, sin números.")
        if mat and (not re.match(r"^[A-Z0-9\-\/]+$", mat) or len(mat) > 20):
            errors['matricula_mpps'] = ValidationError("La matrícula MPPS solo debe contener letras, números, guiones y barras diagonales (máx 20 caracteres).")
        if col and (not re.match(r"^[A-Z0-9\-\/]+$", col) or len(col) > 20):
            errors['nro_colegiado'] = ValidationError("El número de colegiado solo debe contener letras, números, guiones y barras diagonales (máx 20 caracteres).")
        if self.fecha_carta_conducta:
            hoy = date.today()
            if self.fecha_carta_conducta > hoy:
                errors['fecha_carta_conducta'] = ValidationError("La fecha de la carta de buena conducta no puede ser posterior a hoy.")
            elif self.fecha_carta_conducta.year < 1970:
                errors['fecha_carta_conducta'] = ValidationError("La fecha de la carta de buena conducta no puede ser anterior a 1970.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class Capacitacion(models.Model):
    expediente = models.ForeignKey(Expediente, on_delete=models.CASCADE, related_name='capacitacion')
    _nombre_actividad_encrypted = models.TextField(blank=True, null=True)
    _institucion_encrypted = models.TextField(blank=True, null=True)
    horas_academicas = models.PositiveIntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(0), MaxValueValidator(10000)]
    )
    _fecha_realizacion_encrypted = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(horas_academicas__gte=0) | Q(horas_academicas__isnull=True),
                name="chk_capacitacion_horas_no_negativas"
            )
        ]

    nombre_actividad = campo_cifrado("_nombre_actividad_encrypted")
    institucion = campo_cifrado("_institucion_encrypted")
    fecha_realizacion = fecha_cifrada("_fecha_realizacion_encrypted")

    def datos_visibles(self):
        datos = []
        if self.nombre_actividad:
            datos.append({'label': 'Nombre de la actividad', 'valor': self.nombre_actividad})
        if self.institucion:
            datos.append({'label': 'Institución', 'valor': self.institucion})
        if self.horas_academicas is not None:
            datos.append({'label': 'Horas académicas', 'valor': self.horas_academicas})
        if self.fecha_realizacion:
            datos.append({'label': 'Fecha de realización', 'valor': self.fecha_realizacion.strftime('%d/%m/%Y')})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        nom = (self.nombre_actividad or "").strip()
        inst = (self.institucion or "").strip()
        if nom:
            if len(nom) > 100:
                errors['nombre_actividad'] = ValidationError("El nombre de la actividad no puede superar 100 caracteres.")
            elif nom.isdigit():
                errors['nombre_actividad'] = ValidationError("El nombre de la actividad debe contener letras, no solo números.")
        if inst:
            if len(inst) > 100:
                errors['institucion'] = ValidationError("El nombre de la institución no puede superar 100 caracteres.")
            elif inst.isdigit():
                errors['institucion'] = ValidationError("El nombre de la institución debe contener letras, no solo números.")
        if self.horas_academicas is not None:
            if self.horas_academicas <= 0:
                errors['horas_academicas'] = ValidationError("Las horas académicas deben ser mayores a 0.")
            elif self.horas_academicas > 10000:
                errors['horas_academicas'] = ValidationError("Las horas académicas no pueden superar 10.000.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"
