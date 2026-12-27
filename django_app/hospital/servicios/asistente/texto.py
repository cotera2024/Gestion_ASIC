from datetime import date, datetime
import difflib
import re
import unicodedata

from hospital.servicios.asistente.validacion import DEPENDENCIAS_VALIDAS, TIPOS_PERSONAL_VALIDOS


def normalizar_texto(texto):
    if not texto:
        return ""
    return "".join(
        c
        for c in unicodedata.normalize("NFD", str(texto))
        if unicodedata.category(c) != "Mn"
    )


def _normalizar_pregunta_para_cache(pregunta: str) -> str:
    if not pregunta:
        return ""
    txt = normalizar_texto(pregunta).lower()
    txt = re.sub(r'[^\w\s]', '', txt)
    return re.sub(r'\s+', ' ', txt).strip()


def calcular_similitud_fuzzy(cadena1: str, cadena2: str) -> float:
    if not cadena1 or not cadena2:
        return 0.0
    c1 = normalizar_texto(cadena1).lower().strip()
    c2 = normalizar_texto(cadena2).lower().strip()
    if c1 == c2:
        return 1.0
    if c1 in c2 or c2 in c1:
        return 0.85
    return difflib.SequenceMatcher(None, c1, c2).ratio()


def _extraer_resumen_plano(html_str: str) -> str:
    if not html_str:
        return ""
    sin_tags = re.sub(r'<[^>]+>', ' ', html_str)
    limpio = re.sub(r'\s+', ' ', sin_tags).strip()
    return limpio[:250]


def _frase_normalizada(texto: str) -> str:
    sin_acentos = "".join(c for c in unicodedata.normalize("NFD", (texto or "").lower()) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w\s]", " ", sin_acentos).split())


def _extraer_nlp_parametro(texto: str, prefijos: list, stop_words: list = None, es_bloque_texto: bool = False) -> str:
    if not texto or not prefijos:
        return ""
    t_low = texto.lower()
    if any(w in t_low for w in ['?', '¿', 'como', 'cómo', 'cual', 'cuál', 'que', 'qué', 'requisito', 'recomienda']):
        pref_union = "|".join([re.escape(p) if not any(c in p for c in ['[', ']', '(', ')', '+', '*', '?']) else p for p in prefijos])
        if not re.search(rf'\b(?:{pref_union})\b\s*(?:es|ser[aá]|:|=)\s*([^\s,;?]{{3,}})', texto, re.IGNORECASE):
            return ""

    pref_str = "|".join([re.escape(p) if not any(c in p for c in ["[", "]", "(", ")", "+", "*", "?"]) else p for p in prefijos])
    lead_in = r"(?:(?:este\s+es\s+el|este\s+es\s+su|esta\s+es\s+la|esta\s+es\s+su|el|la|los|las|su|sus|de|del|ponle\s+de|ponle|asignale|as[ií]gnale|ser[aá]|quiero\s+que\s+el|quiero\s+que\s+la|con\s+el|con\s+la|para\s+el|para\s+la|a|al)\s+)?"
    connector = r"(?:\s+(?:es|ser[aá]|seria|sería|sea|ponle|que\s+sea|dice|diciendo|va\s+a\s+ser))?"
    pattern = rf"{lead_in}\b(?:{pref_str})\b{connector}\s*[:=]?\s*[\"“\']?"

    if stop_words:
        stop_list = list(stop_words) + ["nacio", "nació", "ingreso", "ingresó", "nacimiento"]
        stop_str = "|".join([re.escape(s) for s in stop_list])
        full_pat = rf"{pattern}([\s\S]+?)(?=[\"”\']?\s*(?:,\s*(?:su|el|la|de|con|y)\s+)?\b(?:{stop_str})\b|[\"”\']?\s*$)"
    elif es_bloque_texto:
        full_pat = rf"{pattern}([\s\S]+?)[\"”\']?\s*$"
    else:
        full_pat = rf"{pattern}([^\s,;?]+)[\"”\']?"

    m = re.search(full_pat, str(texto), re.IGNORECASE)
    if m:
        val = m.group(1).strip(' "\'“”')
        val = re.sub(r'[\s,;]+(?:su|el|la|de|con|y)?$', '', val, flags=re.IGNORECASE).strip(' ,;')
        return val
    return ""


def _limpiar_prefijo_conversacional(texto: str, prefijos: list) -> str:
    if not texto or not prefijos:
        return str(texto or "").strip()
    pref_str = "|".join([re.escape(p) if not any(c in p for c in ["[", "]", "(", ")", "+", "*", "?"]) else p for p in prefijos])
    lead_in = r"^(?:(?:este\s+es\s+el|este\s+es\s+su|esta\s+es\s+la|esta\s+es\s+su|el|la|los|las|su|sus|de|del|ponle\s+de|ponle|asignale|as[ií]gnale|ser[aá]|quiero\s+que\s+el|quiero\s+que\s+la|con\s+el|con\s+la|para\s+el|para\s+la|a|al)\s+)?"
    connector = r"(?:\s+(?:es|ser[aá]|seria|sería|sea|ponle|que\s+sea|dice|diciendo|va\s+a\s+ser))?"
    pat = rf"{lead_in}\b(?:{pref_str})\b{connector}\s*[:=]?\s*"
    limpio = re.sub(pat, '', str(texto).strip(), flags=re.IGNORECASE).strip(' "\'“”')
    return limpio


def _sanitizar_nombre_persona(texto: str) -> str:
    if not texto:
        return ""
    palabras_basura = {
        "se", "llama", "llamado", "llamada", "nombre", "nombres", "primer",
        "segundo", "apellido", "apellidos", "su", "es", "el", "la", "los", "las", "de",
        "del", "un", "una", "unos", "unas", "este", "esta", "con", "para", "supervisor",
        "supervisores", "trabajador", "trabajadores", "nuevo", "nueva",
        "usuario", "login", "cuenta", "por", "favor", "hola", "buenas",
        "titulado", "titulada", "seria", "sería", "sera", "será",
        "crear", "crea", "creemos", "registrar", "registra", "registremos",
        "agregar", "agrega", "agreguemos", "poner", "pon", "ponle", "dar",
        "alta", "quiero", "ayuda", "ayudame", "ayúdame", "deseo", "necesito",
        "vamos", "saludos", "sistema", "hospital", "hospitalario", "admin"
    }
    limpio = re.sub(r'[^a-zA-ZáéíóúÁÉÍÓÚñÑ\s]', ' ', str(texto))
    tokens = [t for t in limpio.split() if t.lower() not in palabras_basura and len(t) >= 2]
    return " ".join(tokens).title()


def _es_frase_generica_noticia(texto: str, pregunta: str = "") -> bool:
    if not texto:
        return True
    t = str(texto).strip().lower()
    p = str(pregunta or "").strip().lower()
    if t == p:
        return True
    if t in ["comunicado institucional asic", "noticia", "comunicado", "aviso", "...", "null", "none"]:
        return True
    intenciones = [
        "ayuda", "ayudame", "ayúdame", "registrar una noticia", "crear una noticia",
        "publicar una noticia", "redactar una noticia", "nueva noticia", "nuevo comunicado",
        "publicar noticia", "crear noticia", "redactar noticia", "quiero registrar",
        "quiero publicar", "por favor", "hola", "buenas"
    ]
    if any(i in t for i in intenciones):
        return True
    return False


def _parsear_fecha_flexible(fecha_val):
    if not fecha_val:
        return None
    if isinstance(fecha_val, date):
        return fecha_val
    s = str(fecha_val).strip().lower()
    if s in ["hoy", "today", "actual", "el dia de hoy"]:
        return date.today()

    MESES_ES = {
        "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
        "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
        "noviembre": 11, "diciembre": 12,
        "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
        "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12
    }
    m_texto = re.search(r'(\d{1,2})\s*(?:de)?\s*([a-zñáéíóú]+)\s*(?:del?|de)?\s*(\d{4})', s)
    if m_texto:
        d = int(m_texto.group(1))
        m_nombre = m_texto.group(2).replace('á', 'a').replace('é', 'e').replace('í', 'i').replace('ó', 'o').replace('ú', 'u')
        y = int(m_texto.group(3))
        mes_num = MESES_ES.get(m_nombre)
        if mes_num:
            try:
                return date(y, mes_num, d)
            except ValueError:
                pass

    formatos = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"]
    for fmt in formatos:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    m = re.search(r'(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})', s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    m2 = re.search(r'(\d{4})[\/\-\.](\d{1,2})[\/\-\.](\d{1,2})', s)
    if m2:
        try:
            return date(int(m2.group(1)), int(m2.group(2)), int(m2.group(3)))
        except ValueError:
            pass
    return None


def _normalizar_sexo(valor) -> str:
    v = _frase_normalizada(str(valor or ""))
    if v in ("f", "femenino", "femenina", "mujer"):
        return "F"
    if v in ("m", "masculino", "hombre", "varon"):
        return "M"
    return ""


def _normalizar_tipo_personal(valor) -> str:
    v = _frase_normalizada(str(valor or ""))
    return v if v in TIPOS_PERSONAL_VALIDOS else ""


def _normalizar_dependencia(valor) -> str:
    v = _frase_normalizada(str(valor or ""))
    for dep in DEPENDENCIAS_VALIDAS:
        if v and (v == dep.lower() or (v in dep.lower() and len(v) >= 4)):
            return dep
    return ""
