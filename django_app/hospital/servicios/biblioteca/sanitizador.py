from hospital.carga_diferida import Diferido

bleach = Diferido("bleach")
_CSS_SANITIZER = None

_ETIQUETAS_PERMITIDAS = [
    "a", "abbr", "b", "blockquote", "br", "caption", "code", "col", "colgroup",
    "dd", "del", "div", "dl", "dt", "em", "figcaption", "figure",
    "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "ins",
    "li", "mark", "ol", "p", "pre", "q", "s", "small", "span",
    "strong", "sub", "sup", "table", "tbody", "td", "tfoot", "th", "thead", "tr",
    "u", "ul",
]

_ATRIBUTOS_PERMITIDOS = {
    "*": ["class", "style", "dir", "lang", "title"],
    "a": ["href", "target", "rel", "title", "class", "style"],
    "img": ["src", "alt", "width", "height", "class", "style", "title"],
    "td": ["colspan", "rowspan", "align", "valign", "width", "height", "class", "style"],
    "th": ["colspan", "rowspan", "align", "valign", "width", "height", "scope", "class", "style"],
    "table": ["border", "cellpadding", "cellspacing", "width", "align", "class", "style"],
    "col": ["span", "width", "style"],
    "colgroup": ["span", "width", "style"],
    "ol": ["start", "type", "class", "style"],
    "li": ["value", "class", "style"],
}

_PROPIEDADES_CSS_PERMITIDAS = [
    "background", "background-color", "border", "border-bottom", "border-collapse",
    "border-color", "border-left", "border-radius", "border-right", "border-style",
    "border-top", "border-width", "break-after", "break-before", "color", "display",
    "flex-grow", "float", "font", "font-family", "font-size", "font-style", "font-weight",
    "height", "justify-content", "letter-spacing", "line-height", "list-style",
    "list-style-type", "margin", "margin-bottom", "margin-left", "margin-right",
    "margin-top", "max-height", "max-width", "min-height", "min-width", "padding",
    "padding-bottom", "padding-left", "padding-right", "padding-top",
    "page-break-after", "page-break-before", "text-align", "text-decoration",
    "text-indent", "text-transform", "vertical-align", "white-space", "width",
]

def _obtener_css_sanitizer():
    global _CSS_SANITIZER
    if _CSS_SANITIZER is None:
        from bleach.css_sanitizer import CSSSanitizer
        _CSS_SANITIZER = CSSSanitizer(allowed_css_properties=_PROPIEDADES_CSS_PERMITIDAS)
    return _CSS_SANITIZER


def sanitizar_html_documento(contenido):
    if not contenido:
        return ""
    return bleach.clean(
        str(contenido),
        tags=_ETIQUETAS_PERMITIDAS,
        attributes=_ATRIBUTOS_PERMITIDOS,
        protocols=["http", "https", "mailto"],
        css_sanitizer=_obtener_css_sanitizer(),
        strip=True,
    )
