from datetime import date

from django.db import models

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada
from hospital.nucleo.validadores_ve import validar_telefono_ve


class Residencia(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='residencia')
    _direccion_encrypted = models.TextField(blank=True, null=True)
    _municipio_encrypted = models.TextField(blank=True, null=True)
    _estado_encrypted = models.TextField(blank=True, null=True)
    _parroquia_encrypted = models.TextField(blank=True, null=True)
    _telefono_encrypted = models.TextField(blank=True, null=True)

    direccion = campo_cifrado("_direccion_encrypted")
    municipio = campo_cifrado("_municipio_encrypted")
    estado = campo_cifrado("_estado_encrypted")
    parroquia = campo_cifrado("_parroquia_encrypted")
    telefono = campo_cifrado("_telefono_encrypted")

    def datos_visibles(self):
        datos = []
        if self.direccion:
            datos.append({'label': 'Dirección', 'valor': self.direccion})
        if self.municipio:
            datos.append({'label': 'Municipio', 'valor': self.municipio})
        if self.estado:
            datos.append({'label': 'Estado', 'valor': self.estado})
        if self.parroquia:
            datos.append({'label': 'Parroquia', 'valor': self.parroquia})
        if self.telefono:
            datos.append({'label': 'Teléfono', 'valor': self.telefono})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        mun = (self.municipio or "").strip()
        if mun:
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$", mun) or mun.isdigit():
                errors['municipio'] = ValidationError("El municipio solo puede contener letras y espacios, sin números.")
        est = (self.estado or "").strip()
        if est:
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$", est) or est.isdigit():
                errors['estado'] = ValidationError("El estado solo puede contener letras y espacios, sin números.")
        par = (self.parroquia or "").strip()
        if par:
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$", par) or par.isdigit():
                errors['parroquia'] = ValidationError("La parroquia solo puede contener letras y espacios, sin números.")
        dir_c = (self.direccion or "").strip()
        if dir_c and dir_c.isdigit():
            errors['direccion'] = ValidationError("La dirección debe contener texto descriptivo, no únicamente números.")
        tel = (self.telefono or "").strip()
        if tel and tel not in ["-", ""]:
            ok_tel, _, msg_tel = validar_telefono_ve(tel)
            if not ok_tel:
                errors['telefono'] = ValidationError(msg_tel)
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class CargaFamiliar(models.Model):
    expediente = models.ForeignKey(Expediente, on_delete=models.CASCADE, related_name='cargas_familiares')
    PARENTESCO_CHOICES = [('hijo', 'Hijo/a'), ('padre', 'Padre'), ('madre', 'Madre'), ('conyuge', 'Cónyuge'), ('otro', 'Otro')]
    _nombres_encrypted = models.TextField(blank=True, null=True)
    _cedula_encrypted = models.TextField(blank=True, null=True)
    _fecha_nacimiento_encrypted = models.TextField(blank=True, null=True)
    parentesco = models.CharField(max_length=20, choices=PARENTESCO_CHOICES)
    _especificar_parentesco_encrypted = models.TextField(blank=True, null=True)

    nombres = campo_cifrado("_nombres_encrypted")
    cedula = campo_cifrado("_cedula_encrypted")
    fecha_nacimiento = fecha_cifrada("_fecha_nacimiento_encrypted")
    especificar_parentesco = campo_cifrado("_especificar_parentesco_encrypted")

    def datos_visibles(self):
        datos = []
        if self.nombres:
            datos.append({'label': 'Nombres', 'valor': self.nombres})
        if self.cedula:
            datos.append({'label': 'Cédula', 'valor': self.cedula})
        if self.fecha_nacimiento:
            datos.append({'label': 'Fecha de nacimiento', 'valor': self.fecha_nacimiento.strftime('%d/%m/%Y')})
        parentesco_display = self.get_parentesco_display()
        if self.parentesco == 'otro' and self.especificar_parentesco:
            parentesco_display = f"Otro: {self.especificar_parentesco}"
        datos.append({'label': 'Parentesco', 'valor': parentesco_display})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        nom = (self.nombres or "").strip()
        if nom:
            if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \.\-]+$", nom) or nom.isdigit():
                errors['nombres'] = ValidationError("El nombre del familiar solo debe contener letras y espacios, sin números.")
        ced = (self.cedula or "").strip()
        if ced:
            ced_clean = re.sub(r'^[VEve]-?', '', ced).strip()
            ced_clean = re.sub(r'[\.\s]', '', ced_clean)
            if not ced_clean.isdigit() or len(ced_clean) < 6 or len(ced_clean) > 9:
                errors['cedula'] = ValidationError("La cédula del familiar debe contener entre 6 y 9 dígitos numéricos (ej: 7, 8 o 9 dígitos).")
        if self.parentesco == 'otro':
            esp = (self.especificar_parentesco or "").strip()
            if not esp:
                errors['especificar_parentesco'] = ValidationError("Debe especificar el parentesco si seleccionó 'Otro'.")
            elif not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñÜü \-]+$", esp) or esp.isdigit():
                errors['especificar_parentesco'] = ValidationError("El parentesco solo debe contener letras, sin números.")
        if self.fecha_nacimiento:
            hoy = date.today()
            if self.fecha_nacimiento > hoy:
                errors['fecha_nacimiento'] = ValidationError("La fecha de nacimiento del familiar no puede ser futura.")
            elif self.fecha_nacimiento.year < hoy.year - 120:
                errors['fecha_nacimiento'] = ValidationError(f"La fecha de nacimiento no puede ser anterior a {hoy.year - 120}.")
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"


class DotacionSocial(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='dotacion_social')
    _comite_salud_encrypted = models.TextField(blank=True, null=True)
    _consejo_comunal_encrypted = models.TextField(blank=True, null=True)
    _pertenece_movimiento_encrypted = models.TextField(blank=True, null=True)
    _talla_camisa_encrypted = models.TextField(blank=True, null=True)
    _talla_pantalon_encrypted = models.TextField(blank=True, null=True)
    _talla_calzado_encrypted = models.TextField(blank=True, null=True)
    _talla_gorra_encrypted = models.TextField(blank=True, null=True)

    comite_salud = campo_cifrado("_comite_salud_encrypted")
    consejo_comunal = campo_cifrado("_consejo_comunal_encrypted")
    pertenece_movimiento = campo_cifrado("_pertenece_movimiento_encrypted")
    talla_camisa = campo_cifrado("_talla_camisa_encrypted")
    talla_pantalon = campo_cifrado("_talla_pantalon_encrypted")
    talla_calzado = campo_cifrado("_talla_calzado_encrypted")
    talla_gorra = campo_cifrado("_talla_gorra_encrypted")

    def datos_visibles(self):
        datos = []
        if self.comite_salud:
            datos.append({'label': 'Comité de salud', 'valor': self.comite_salud})
        if self.consejo_comunal:
            datos.append({'label': 'Consejo comunal', 'valor': self.consejo_comunal})
        if self.pertenece_movimiento:
            datos.append({'label': 'Pertenece a movimiento', 'valor': self.pertenece_movimiento})
        if self.talla_camisa:
            datos.append({'label': 'Talla de camisa', 'valor': self.talla_camisa})
        if self.talla_pantalon:
            datos.append({'label': 'Talla de pantalón', 'valor': self.talla_pantalon})
        if self.talla_calzado:
            datos.append({'label': 'Talla de calzado', 'valor': self.talla_calzado})
        if self.talla_gorra:
            datos.append({'label': 'Talla de gorra', 'valor': self.talla_gorra})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        errors = {}
        if self.comite_salud and str(self.comite_salud).strip().isdigit():
            errors['comite_salud'] = ValidationError("El comité de salud debe contener letras, no únicamente números.")
        if self.consejo_comunal and str(self.consejo_comunal).strip().isdigit():
            errors['consejo_comunal'] = ValidationError("El consejo comunal debe contener letras, no únicamente números.")
        if self.pertenece_movimiento and str(self.pertenece_movimiento).strip().isdigit():
            errors['pertenece_movimiento'] = ValidationError("El movimiento debe contener letras, no únicamente números.")
        if self.talla_pantalon:
            val = str(self.talla_pantalon).strip()
            if val.isdigit():
                num = int(val)
                if num < 10 or num > 60:
                    errors['talla_pantalon'] = ValidationError("La talla de pantalón numérica debe estar entre 10 y 60.")
        if self.talla_calzado:
            val = str(self.talla_calzado).strip().replace(',', '.')
            try:
                num = float(val)
                if num < 20 or num > 55:
                    errors['talla_calzado'] = ValidationError("La talla de calzado debe estar entre 20 y 55.")
            except ValueError:
                pass
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self._meta.verbose_name} #{self.pk}"
