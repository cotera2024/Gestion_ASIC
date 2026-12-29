import hashlib
import logging

from django.core.exceptions import ValidationError
from django.db import transaction

from hospital.nucleo.json_rapido import a_json_bytes
from hospital.nucleo.reglas import entero_o_none, validar_carpeta

logger = logging.getLogger(__name__)


class GestorCarpetasServicio:

    def __init__(
        self,
        *,
        modelo_carpeta,
        modelo_item,
        campo_fk,
        campo_nombre_item,
        tipo_item,
        filtro_carpetas=None,
        defaults_crear_carpeta=None,
        campos_defer_item=(),
        incluir_es_editable=False,
        orden_carpetas="nombre",
        on_items_changed=None,
    ):
        self.modelo_carpeta = modelo_carpeta
        self.modelo_item = modelo_item
        self.campo_fk = campo_fk
        self.campo_nombre_item = campo_nombre_item
        self.tipo_item = tipo_item
        self.filtro_carpetas = dict(filtro_carpetas or {})
        self.defaults_crear_carpeta = dict(defaults_crear_carpeta or {})
        self.campos_defer_item = tuple(campos_defer_item)
        self.incluir_es_editable = bool(incluir_es_editable)
        self.orden_carpetas = orden_carpetas
        self.on_items_changed = on_items_changed

    def resumen_carpeta(self, carpeta):
        return {
            "id": str(carpeta.id),
            "nombre": carpeta.nombre,
            "icono": carpeta.icono or "fa-folder",
            "en_papelera": bool(carpeta.en_papelera),
        }

    def resumen_item(self, item):
        fk_id = getattr(item, f"{self.campo_fk}_id")
        data = {
            "id": str(item.id),
            "nombre": getattr(item, self.campo_nombre_item),
            "fecha": item.fecha_creacion.strftime("%d/%m") if item.fecha_creacion else "--/--",
            "folder_id": str(fk_id) if fk_id else "0",
            "en_papelera": bool(item.en_papelera),
        }
        if self.incluir_es_editable:
            data["es_editable"] = bool(item.es_editable)
        return data

    def construir_estado(self):
        carpetas_qs = self.modelo_carpeta.objects.filter(**self.filtro_carpetas).order_by(self.orden_carpetas, "id")
        items_qs = self.modelo_item.objects.order_by("-fecha_creacion", "-id")
        if self.campos_defer_item:
            items_qs = items_qs.defer(*self.campos_defer_item)

        carpetas = [self.resumen_carpeta(c) for c in carpetas_qs]
        items = [self.resumen_item(i) for i in items_qs]
        firma_bytes = a_json_bytes({"c": carpetas, "i": items}, ordenado=True)
        version = hashlib.sha1(firma_bytes, usedforsecurity=False).hexdigest()[:16]
        return {
            "version": version,
            "carpetas": carpetas,
            "items": items,
        }

    def obtener_estado(self, version_cliente=None):
        estado = self.construir_estado()
        if version_cliente and str(version_cliente).strip() == estado["version"]:
            return {"status": "ok", "changed": False, "version": estado["version"]}
        return {"status": "ok", "changed": True, **estado}

    def _version_actual(self):
        return self.construir_estado()["version"]

    def crear_carpeta(self, nombre_raw, icono_raw):
        try:
            nombre, icono = validar_carpeta(nombre_raw, icono_raw)
        except ValidationError as e:
            return {"status": "error", "msg": e.messages[0]}, 400

        carpeta = self.modelo_carpeta.objects.create(
            nombre=nombre,
            icono=icono,
            en_papelera=False,
            **self.defaults_crear_carpeta,
        )
        resumen = self.resumen_carpeta(carpeta)
        return (
            {
                "status": "ok",
                "id": carpeta.id,
                "nombre": carpeta.nombre,
                "icono": carpeta.icono,
                "carpeta": resumen,
                "version": self._version_actual(),
            },
            200,
        )

    def editar_carpeta(self, carpeta_id_raw, nombre_raw, icono_raw):
        carpeta_id = entero_o_none(carpeta_id_raw)
        if not carpeta_id:
            return {"status": "error", "msg": "Identificador de carpeta no válido"}, 400

        carpeta = self.modelo_carpeta.objects.filter(id=carpeta_id, **self.filtro_carpetas).first()
        if not carpeta:
            return {"status": "error", "msg": "Carpeta no encontrada"}, 404

        try:
            nombre, icono = validar_carpeta(nombre_raw, icono_raw)
        except ValidationError as e:
            return {"status": "error", "msg": e.messages[0]}, 400

        carpeta.nombre = nombre
        carpeta.icono = icono
        carpeta.save(update_fields=["nombre", "icono"])
        resumen = self.resumen_carpeta(carpeta)
        return (
            {
                "status": "ok",
                "id": carpeta.id,
                "nombre": carpeta.nombre,
                "icono": carpeta.icono,
                "carpeta": resumen,
                "version": self._version_actual(),
            },
            200,
        )

    def procesar_movimiento(self, tipo, item_id_raw, destino, post_data=None):
        post_data = post_data or {}

        if destino == "editar_carpeta":
            return self.editar_carpeta(
                item_id_raw,
                post_data.get("nombre"),
                post_data.get("icono") or post_data.get("icon"),
            )

        if destino == "vaciar":
            with transaction.atomic():
                pks_borrados = list(self.modelo_item.objects.filter(en_papelera=True).values_list("id", flat=True))
                self.modelo_item.objects.filter(en_papelera=True).delete()
                self.modelo_carpeta.objects.filter(en_papelera=True, **self.filtro_carpetas).delete()
                if self.on_items_changed and pks_borrados:
                    self.on_items_changed(pks_borrados)
            return {"status": "ok", "msg": "Papelera vaciada", "version": self._version_actual()}, 200

        item_id = entero_o_none(item_id_raw)
        if not item_id:
            return {"status": "error", "msg": "Identificador no válido"}, 400

        if destino == "eliminar_definitivo":
            if tipo == self.tipo_item:
                self.modelo_item.objects.filter(id=item_id).delete()
                return {
                    "status": "ok",
                    "deleted_item_ids": [str(item_id)],
                    "version": self._version_actual(),
                }, 200
            if tipo == "carpeta":
                with transaction.atomic():
                    hijos_qs = self.modelo_item.objects.filter(
                        **{f"{self.campo_fk}_id": item_id, "en_papelera": True}
                    )
                    deleted_pks = list(hijos_qs.values_list("id", flat=True))
                    deleted_ids = [str(x) for x in deleted_pks]
                    hijos_qs.delete()
                    self.modelo_carpeta.objects.filter(id=item_id).delete()
                    if self.on_items_changed and deleted_pks:
                        self.on_items_changed(deleted_pks)
                return {
                    "status": "ok",
                    "deleted_item_ids": deleted_ids,
                    "version": self._version_actual(),
                }, 200
            return {"status": "error", "msg": "Tipo no válido"}, 400

        if tipo == self.tipo_item:
            qs = self.modelo_item.objects.select_related(self.campo_fk).filter(id=item_id)
            if self.campos_defer_item:
                qs = qs.defer(*self.campos_defer_item)
            obj = qs.first()
            if not obj:
                return {"status": "error", "msg": f"{self.tipo_item.capitalize()} no encontrado"}, 404

            if destino == "papelera":
                obj.en_papelera = True
            elif destino == "restaurar":
                carpeta_actual = getattr(obj, self.campo_fk)
                if not (carpeta_actual and not carpeta_actual.en_papelera):
                    setattr(obj, self.campo_fk, None)
                obj.en_papelera = False
            elif destino == "0":
                setattr(obj, self.campo_fk, None)
                obj.en_papelera = False
            else:
                dest_id = entero_o_none(destino)
                carpeta = (
                    self.modelo_carpeta.objects.filter(
                        id=dest_id, en_papelera=False, **self.filtro_carpetas
                    ).first()
                    if dest_id
                    else None
                )
                if not carpeta:
                    return {"status": "error", "msg": "Carpeta de destino no disponible"}, 400
                setattr(obj, self.campo_fk, carpeta)
                obj.en_papelera = False

            obj.save()
            resumen = self.resumen_item(obj)
            resumen["status"] = "ok"
            resumen["version"] = self._version_actual()
            return resumen, 200

        if tipo == "carpeta":
            if destino not in ("papelera", "restaurar"):
                return {"status": "error", "msg": "Destino no válido para carpeta"}, 400

            obj = self.modelo_carpeta.objects.filter(id=item_id, **self.filtro_carpetas).first()
            if not obj:
                return {"status": "error", "msg": "Carpeta no encontrada"}, 404

            hijos_qs = self.modelo_item.objects.filter(**{f"{self.campo_fk}_id": obj.id})
            if self.campos_defer_item:
                hijos_qs = hijos_qs.defer(*self.campos_defer_item)
            hijos = list(hijos_qs)
            hijos_pks = [h.id for h in hijos]
            item_ids = [str(h.id) for h in hijos]

            nuevo_estado_papelera = destino == "papelera"
            with transaction.atomic():
                obj.en_papelera = nuevo_estado_papelera
                obj.save(update_fields=["en_papelera"])
                self.modelo_item.objects.filter(**{f"{self.campo_fk}_id": obj.id}).update(
                    en_papelera=nuevo_estado_papelera
                )
                if self.on_items_changed and hijos_pks:
                    self.on_items_changed(hijos_pks)

            items_meta = []
            for h in hijos:
                h.en_papelera = nuevo_estado_papelera
                items_meta.append(self.resumen_item(h))

            return (
                {
                    "status": "ok",
                    "folder_id": str(obj.id),
                    "en_papelera": obj.en_papelera,
                    "nombre": obj.nombre,
                    "icono": obj.icono or "fa-folder",
                    "item_ids": item_ids,
                    "items": items_meta,
                    "version": self._version_actual(),
                },
                200,
            )

        return {"status": "error", "msg": "Tipo no válido"}, 400
