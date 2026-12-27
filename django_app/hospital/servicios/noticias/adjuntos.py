from types import SimpleNamespace

from django.contrib import messages
from django.core.exceptions import ValidationError
import dateutil.parser

from hospital.validacion_archivos import validar_contenido_archivo


def _archivo_noticia_valido(request, archivo):
    try:
        validar_contenido_archivo(archivo, f"El archivo '{archivo.name}'")
        return True
    except ValidationError as e_arch:
        messages.error(request, f"{e_arch.messages[0]}")
        return False


ALLOWED_IMG_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.avif'}
MAX_IMG_SIZE = 10 * 1024 * 1024
ALLOWED_DOC_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.txt'}
MAX_DOC_SIZE = 15 * 1024 * 1024
ALLOWED_REACTIONS = {'like', 'love', 'haha', 'wow', 'sad', 'angry'}


class ImagenWrapper:
    def __init__(self, data):
        self.id = data['id']
        self.imagen = SimpleNamespace(url=data['imagen']['url'])


class ArchivoWrapper:
    def __init__(self, data):
        self.id = data['id']
        url = data['archivo']['url']
        nombre = data['archivo'].get('name') or url.rsplit('/', 1)[-1]
        self.archivo = SimpleNamespace(url=url, name=nombre)


class ImagenesQuerySet:
    def __init__(self, imagenes_data):
        self._imagenes = [ImagenWrapper(img) for img in imagenes_data]
    def all(self):
        return self._imagenes
    def count(self):
        return len(self._imagenes)


class ArchivosQuerySet:
    def __init__(self, archivos_data):
        self._archivos = [ArchivoWrapper(arch) for arch in archivos_data]
    def all(self):
        return self._archivos
    def count(self):
        return len(self._archivos)


class ReaccionesQuerySet:
    def __init__(self, total):
        self._total = total
    def count(self):
        return self._total


class PlanillaAsociadaWrapper:
    def __init__(self, data):
        if isinstance(data, dict):
            self.id = data.get('id')
            self.nombre = data.get('nombre', '')
        else:
            self.id = getattr(data, 'id', None)
            self.nombre = getattr(data, 'nombre', '')

    def __bool__(self):
        return bool(self.id)


class NoticiaCacheWrapper:
    def __init__(self, data):
        self.id = data['id']
        self.titulo = data['titulo']
        self.contenido = data['contenido']
        self.fecha_publicacion = dateutil.parser.isoparse(data['fecha_publicacion'])
        self.activo = data['activo']
        self.planilla_asociada_id = data.get('planilla_asociada_id')
        self._planilla_asociada = data.get('planilla_asociada')
        self._json_campos = data.get('json_campos')
        self.user_reaction = data.get('user_reaction')
        self._imagenes = data.get('imagenes', [])
        self._archivos = data.get('archivos', [])
        self._total_reacciones = data.get('total_reacciones', 0)

    @property
    def planilla_asociada(self):
        if self._planilla_asociada:
            return PlanillaAsociadaWrapper(self._planilla_asociada)
        if self.planilla_asociada_id:
            from hospital.models import PlanillaDinamica
            try:
                p = PlanillaDinamica.objects.get(id=self.planilla_asociada_id)
                self._planilla_asociada = {"id": p.id, "nombre": p.nombre}
                return PlanillaAsociadaWrapper(self._planilla_asociada)
            except PlanillaDinamica.DoesNotExist:
                return None
        return None

    @property
    def json_campos(self):
        if self._json_campos:
            return self._json_campos
        if self.planilla_asociada_id:
            from hospital.models import PlanillaDinamica
            try:
                p = PlanillaDinamica.objects.get(id=self.planilla_asociada_id)
                campos_val = p.campos
                if isinstance(campos_val, str):
                    self._json_campos = campos_val
                else:
                    from hospital.nucleo.json_rapido import a_json
                    self._json_campos = a_json(campos_val)
                return self._json_campos
            except PlanillaDinamica.DoesNotExist:
                return "[]"
        return "[]"

    @property
    def imagenes(self):
        return ImagenesQuerySet(self._imagenes)

    @property
    def archivos(self):
        return ArchivosQuerySet(self._archivos)

    @property
    def reacciones(self):
        return ReaccionesQuerySet(self._total_reacciones)
