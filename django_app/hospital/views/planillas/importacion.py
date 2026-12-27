from datetime import date
import logging
import zipfile

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.text import slugify

from hospital.carga_diferida import Diferido
from hospital.models import Carpeta, PlanillaDinamica, RespuestaPlanilla
from hospital.nucleo.reglas import entero_o_none
from hospital.validacion_archivos import validar_contenido_archivo

logger = logging.getLogger(__name__)
MAX_COLUMNAS_IMPORTACION = 100
MAX_FILAS_IMPORTACION = 5000
MAX_ZIP_DESCOMPRIMIDO_BYTES = 50 * 1024 * 1024

pd = Diferido("pandas")
openpyxl = Diferido("openpyxl")


def limpiar_valor_celda_excel(val):
    if pd.isna(val) or val is None:
        return ""
    if isinstance(val, float):
        if val.is_integer():
            return str(int(val))
        return str(val)
    if isinstance(val, (int, bool)):
        return str(val)
    if isinstance(val, (pd.Timestamp, date)):
        if hasattr(val, "time") and val.time() == pd.Timestamp("00:00:00").time():
            return val.strftime("%Y-%m-%d")
        return str(val)
    val_str = str(val).strip()
    if val_str.endswith(".0") and val_str[:-2].replace("-", "").isdigit():
        return val_str[:-2]
    if val_str.lower() in ("nan", "none", "null"):
        return ""
    return val_str


def _generar_nombre_campo_seguro(etiqueta, usados, indice):
    base = slugify(str(etiqueta or "")).replace("-", "_")
    if not base or base[0].isdigit():
        base = f"campo_{base}" if base else f"campo_{indice}"
    base = base[:48]
    candidato = base
    n = 2
    while candidato in usados:
        candidato = f"{base}_{n}"
        n += 1
    usados.add(candidato)
    return candidato


def _validar_zip_xlsx(excel_file):
    try:
        excel_file.seek(0)
        with zipfile.ZipFile(excel_file) as zf:
            total_descomprimido = sum(info.file_size for info in zf.infolist())
            if total_descomprimido > MAX_ZIP_DESCOMPRIMIDO_BYTES:
                raise ValidationError("El archivo Excel expandido supera el límite de seguridad permitido (50 MB).")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("El archivo .xlsx no tiene una estructura válida o está dañado.")
    finally:
        try:
            excel_file.seek(0)
        except Exception:
            pass


def _leer_planilla_excel(excel_file):
    try:
        validar_contenido_archivo(excel_file, "El archivo Excel")
        if excel_file.name.lower().endswith(".xlsx"):
            _validar_zip_xlsx(excel_file)
    except ValidationError as e_arch:
        return JsonResponse({"status": "error", "msg": e_arch.messages[0]}, status=400)
    return None


def importar_planilla_excel(request):
    if request.method == "POST" and request.FILES.get("archivo_excel"):
        excel_file = request.FILES["archivo_excel"]
        nombre_planilla = (request.POST.get("nombre_nueva_planilla") or "Importación Excel").strip()[:100]
        if not nombre_planilla:
            nombre_planilla = "Importación Excel"

        carpeta_id = entero_o_none(request.POST.get("carpeta"))
        carpeta = Carpeta.objects.filter(id=carpeta_id, en_papelera=False).first() if carpeta_id else None

        nombre_archivo = excel_file.name.lower()
        if not (nombre_archivo.endswith(".xlsx") or nombre_archivo.endswith(".xls")):
            return JsonResponse(
                {"status": "error", "msg": "Formato de archivo inválido. Solo se admiten archivos Excel (.xlsx, .xls)."},
                status=400,
            )

        MAX_SIZE = 5 * 1024 * 1024
        if excel_file.size > MAX_SIZE:
            mb_actual = excel_file.size / (1024 * 1024)
            return JsonResponse(
                {"status": "error", "msg": f"El archivo excede el tamaño máximo permitido de 5 MB ({mb_actual:.1f} MB detectados)."},
                status=400,
            )

        respuesta = _leer_planilla_excel(excel_file)
        if respuesta is not None:
            return respuesta

        engine = "openpyxl"
        if nombre_archivo.endswith(".xls"):
            try:
                import xlrd  # noqa: F401
                engine = "xlrd"
            except ImportError:
                return JsonResponse(
                    {
                        "status": "error",
                        "msg": "Para archivos antiguos (.xls) se requiere el motor 'xlrd'. Por favor convierta el archivo a .xlsx o solicite asistencia.",
                    },
                    status=400,
                )

        try:
            excel_file.seek(0)
            with pd.ExcelFile(excel_file, engine=engine) as xls:
                total_hojas = len(xls.sheet_names)
                df_raw = pd.read_excel(xls, sheet_name=0, header=None, nrows=MAX_FILAS_IMPORTACION + 1)

            if df_raw.empty:
                return JsonResponse(
                    {"status": "error", "msg": "El archivo Excel está completamente vacío."},
                    status=400,
                )

            truncado = len(df_raw) > MAX_FILAS_IMPORTACION
            if truncado:
                df_raw = df_raw.iloc[:MAX_FILAS_IMPORTACION].copy()

            header_idx = 0
            max_non_nulls = 0
            for i, row in df_raw.head(20).iterrows():
                non_null_count = row.count()
                if non_null_count > max_non_nulls:
                    max_non_nulls = non_null_count
                    header_idx = i

            new_header = df_raw.iloc[header_idx]
            df = df_raw.iloc[header_idx + 1 :].copy()
            df.columns = new_header

            valid_cols_mask = [
                bool(str(c).strip() and str(c).strip().lower() != "nan" and not str(c).strip().startswith("Unnamed"))
                for c in df.columns
            ]
            df = df.loc[:, valid_cols_mask]

            if df.empty or len(df.columns) == 0:
                return JsonResponse(
                    {"status": "error", "msg": "No se encontraron columnas de datos válidas después del encabezado."},
                    status=400,
                )
            if len(df.columns) > MAX_COLUMNAS_IMPORTACION:
                return JsonResponse(
                    {"status": "error", "msg": f"El archivo supera el máximo permitido de {MAX_COLUMNAS_IMPORTACION} columnas."},
                    status=400,
                )

            etiquetas_limpias = []
            nombres_seguros = []
            conteo_etiquetas = {}
            nombres_usados = set()

            for idx, col in enumerate(df.columns, start=1):
                etiqueta = str(col).strip()
                if etiqueta in conteo_etiquetas:
                    conteo_etiquetas[etiqueta] += 1
                    etiqueta = f"{etiqueta}_{conteo_etiquetas[etiqueta]}"
                else:
                    conteo_etiquetas[etiqueta] = 1
                etiquetas_limpias.append(etiqueta)
                nombres_seguros.append(_generar_nombre_campo_seguro(etiqueta, nombres_usados, idx))

            df.columns = nombres_seguros

            df.dropna(how="all", inplace=True)

            campos_estructura = [
                {
                    "type": "text",
                    "required": False,
                    "label": etiqueta,
                    "className": "form-control",
                    "name": nombre_seguro,
                    "access": False,
                    "subtype": "text",
                }
                for etiqueta, nombre_seguro in zip(etiquetas_limpias, nombres_seguros)
            ]

            registros = df.to_dict("records")
            filas_a_insertar = []
            for fila in registros:
                datos_limpios = {}
                tiene_contenido = False
                for k, v in fila.items():
                    val_limpio = limpiar_valor_celda_excel(v)
                    if val_limpio != "":
                        tiene_contenido = True
                    datos_limpios[k] = val_limpio
                if tiene_contenido:
                    filas_a_insertar.append(datos_limpios)

            if not filas_a_insertar:
                return JsonResponse(
                    {"status": "error", "msg": "El archivo no contiene filas de datos con información útil."},
                    status=400,
                )

            with transaction.atomic():
                nueva_planilla = PlanillaDinamica.objects.create(
                    nombre=nombre_planilla,
                    campos=campos_estructura,
                    carpeta=carpeta,
                    fecha_creacion=timezone.now(),
                )

                lista_respuestas = [
                    RespuestaPlanilla(
                        planilla=nueva_planilla,
                        datos=datos,
                        fecha_respuesta=timezone.now(),
                    )
                    for datos in filas_a_insertar
                ]
                RespuestaPlanilla.objects.bulk_create(lista_respuestas, batch_size=1000)

            avisos = []
            if total_hojas > 1:
                avisos.append(f"Se importó la primera hoja de {total_hojas}.")
            if truncado:
                avisos.append(f"Se alcanzó el límite de {MAX_FILAS_IMPORTACION} filas.")
            sufijo = (" " + " ".join(avisos)) if avisos else ""

            return JsonResponse(
                {
                    "status": "ok",
                    "msg": f"Encabezado detectado en la fila {header_idx + 1}. Se importaron {len(filas_a_insertar)} registros en {len(campos_estructura)} columnas.{sufijo}",
                    "planilla_id": nueva_planilla.id,
                    "truncado": truncado,
                    "total_hojas": total_hojas,
                }
            )
        except Exception:
            logger.exception("Error al importar planilla Excel '%s'", nombre_planilla)
            return JsonResponse(
                {"status": "error", "msg": "No se pudo procesar el archivo Excel. Verifica que no esté dañado o protegido."},
                status=400,
            )
    return JsonResponse({"status": "error", "msg": "Petición inválida"}, status=400)
