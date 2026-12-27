from datetime import date

from django.db import models

from hospital.models.expedientes.base import Expediente
from hospital.nucleo.campos_cifrados import campo_cifrado, fecha_cifrada


class CategoriaPersonalizada(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='personalizado')
    _nombre_categoria_encrypted = models.TextField(blank=True, null=True)
    _descripcion_encrypted = models.TextField(blank=True, null=True)
    incluir_detalles_formales = models.BooleanField(
        default=False,
        verbose_name="¿Desea incluir detalles formales de control?"
    )
    _entidad_emisora_encrypted = models.TextField(blank=True, null=True)
    _nro_control_oficio_encrypted = models.TextField(blank=True, null=True)
    _fecha_emision_encrypted = models.TextField(blank=True, null=True)
    _fecha_vencimiento_encrypted = models.TextField(blank=True, null=True)

    nombre_categoria = campo_cifrado("_nombre_categoria_encrypted")
    descripcion = campo_cifrado("_descripcion_encrypted")
    entidad_emisora = campo_cifrado("_entidad_emisora_encrypted")
    nro_control_oficio = campo_cifrado("_nro_control_oficio_encrypted")
    fecha_emision = fecha_cifrada("_fecha_emision_encrypted")
    fecha_vencimiento = fecha_cifrada("_fecha_vencimiento_encrypted")

    def __str__(self):
        return self.nombre_categoria or ""

    def datos_visibles(self):
        datos = []
        if self.nombre_categoria:
            datos.append({'label': 'Nombre del Documento/Categoría', 'valor': self.nombre_categoria})
        if self.descripcion:
            datos.append({'label': 'Descripción', 'valor': self.descripcion})
        if self.incluir_detalles_formales or self.entidad_emisora or self.nro_control_oficio or self.fecha_emision or self.fecha_vencimiento:
            if self.entidad_emisora:
                datos.append({'label': 'Entidad u Organismo Emisor', 'valor': self.entidad_emisora})
            if self.nro_control_oficio:
                datos.append({'label': 'Nº de Control u Oficio', 'valor': self.nro_control_oficio})
            if self.fecha_emision:
                datos.append({'label': 'Fecha de Emisión', 'valor': self.fecha_emision.strftime('%d/%m/%Y')})
            if self.fecha_vencimiento:
                datos.append({'label': 'Fecha de Vencimiento', 'valor': self.fecha_vencimiento.strftime('%d/%m/%Y')})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        if not (self.nombre_categoria or "").strip():
            errors['nombre_categoria'] = ValidationError("El nombre de la categoría o documento personalizado es obligatorio.")
        elif self.nombre_categoria.strip().isdigit():
            errors['nombre_categoria'] = ValidationError("El nombre de la categoría debe contener letras descriptivas, no únicamente números.")
        elif len(self.nombre_categoria.strip()) > 100:
            errors['nombre_categoria'] = ValidationError("El nombre de la categoría no debe exceder 100 caracteres.")

        if self.incluir_detalles_formales:
            ent = (self.entidad_emisora or "").strip()
            if ent:
                if ent.isdigit():
                    errors['entidad_emisora'] = ValidationError("La entidad emisora debe contener letras o nombres de institución.")
                elif len(ent) > 120:
                    errors['entidad_emisora'] = ValidationError("La entidad emisora no puede exceder 120 caracteres.")

            nro = (self.nro_control_oficio or "").strip()
            if nro:
                if not re.match(r"^[A-Za-z0-9\-\.\/\s]+$", nro):
                    errors['nro_control_oficio'] = ValidationError("El número de control u oficio contiene caracteres no permitidos.")
                elif len(nro) > 50:
                    errors['nro_control_oficio'] = ValidationError("El número de control u oficio no puede exceder 50 caracteres.")

            if self.fecha_emision:
                hoy = date.today()
                if self.fecha_emision > hoy:
                    errors['fecha_emision'] = ValidationError("La fecha de emisión no puede ser futura.")
                elif self.fecha_emision.year < 1970:
                    errors['fecha_emision'] = ValidationError("La fecha de emisión no puede ser anterior a 1970.")

            if self.fecha_vencimiento and self.fecha_emision:
                if self.fecha_vencimiento < self.fecha_emision:
                    errors['fecha_vencimiento'] = ValidationError("La fecha de vencimiento no puede ser anterior a la fecha de emisión.")

        if errors:
            raise ValidationError(errors)


class DeclaracionPatrimonio(models.Model):
    expediente = models.OneToOneField(Expediente, on_delete=models.CASCADE, related_name='declaracion_patrimonio')
    TIPO_DECLARACION_CHOICES = [
        ("ingreso", "Declaración de Ingreso al Cargo"),
        ("actualizacion", "Actualización Anual Ordinaria"),
        ("cese", "Declaración por Cese de Funciones"),
    ]
    tipo_declaracion = models.CharField(max_length=30, choices=TIPO_DECLARACION_CHOICES, default="ingreso")
    _nro_certificado_cgr_encrypted = models.TextField(blank=True, null=True)
    _fecha_declaracion_encrypted = models.TextField(blank=True, null=True)
    _ejercicio_fiscal_encrypted = models.TextField(blank=True, null=True)
    _organismo_adscrito_encrypted = models.TextField(blank=True, null=True)

    nro_certificado_cgr = campo_cifrado("_nro_certificado_cgr_encrypted")
    fecha_declaracion = fecha_cifrada("_fecha_declaracion_encrypted")
    ejercicio_fiscal = campo_cifrado("_ejercicio_fiscal_encrypted", a_texto=True)
    organismo_adscrito = campo_cifrado("_organismo_adscrito_encrypted")

    def __str__(self):
        return f"{self.get_tipo_declaracion_display()} ({self.ejercicio_fiscal or 'CGR'})"

    def datos_visibles(self):
        datos = []
        datos.append({'label': 'Tipo de declaración', 'valor': self.get_tipo_declaracion_display()})
        if self.nro_certificado_cgr:
            datos.append({'label': 'Nº Certificado / Comprobante CGR', 'valor': self.nro_certificado_cgr})
        if self.fecha_declaracion:
            datos.append({'label': 'Fecha de presentación', 'valor': self.fecha_declaracion.strftime('%d/%m/%Y')})
        if self.ejercicio_fiscal:
            datos.append({'label': 'Ejercicio fiscal', 'valor': self.ejercicio_fiscal})
        if self.organismo_adscrito:
            datos.append({'label': 'Órgano / Ente adscrito', 'valor': self.organismo_adscrito})
        return datos

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        import re
        errors = {}
        cert = (self.nro_certificado_cgr or "").strip()
        if cert:
            if not re.match(r"^[A-Za-z0-9\-\.\/\s]+$", cert):
                errors['nro_certificado_cgr'] = ValidationError("El certificado CGR solo debe contener letras, números, guiones y barras.")
            elif len(cert) < 4 or len(cert) > 50:
                errors['nro_certificado_cgr'] = ValidationError("El número de certificado CGR debe tener entre 4 y 50 caracteres.")
        if self.fecha_declaracion:
            hoy = date.today()
            if self.fecha_declaracion > hoy:
                errors['fecha_declaracion'] = ValidationError("La fecha de la declaración jurada no puede ser futura.")
            elif self.fecha_declaracion.year < 2000:
                errors['fecha_declaracion'] = ValidationError("La fecha de declaración jurada no puede ser anterior al año 2000.")
        if self.ejercicio_fiscal:
            ef = str(self.ejercicio_fiscal).strip()
            hoy = date.today()
            if not ef.isdigit() or len(ef) != 4 or int(ef) < 2000 or int(ef) > (hoy.year + 1):
                errors['ejercicio_fiscal'] = ValidationError(f"El ejercicio fiscal debe ser un año válido de 4 dígitos entre 2000 y {hoy.year + 1}.")
        org = (self.organismo_adscrito or "").strip()
        if org:
            if org.isdigit():
                errors['organismo_adscrito'] = ValidationError("El órgano o ente adscrito no puede ser solo numérico.")
            elif len(org) > 120:
                errors['organismo_adscrito'] = ValidationError("El ente adscrito no puede superar 120 caracteres.")
        if errors:
            raise ValidationError(errors)
