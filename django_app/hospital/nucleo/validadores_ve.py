import re


PREFIJOS_TELEFONICOS_VE = {
    '0412', '0414', '0424', '0416', '0426',
    '0212', '0234', '0235', '0238', '0239', '0241', '0242', '0243', '0244', '0245', '0246', '0247', '0248', '0249',
    '0251', '0252', '0253', '0254', '0255', '0256', '0257', '0258', '0259',
    '0261', '0262', '0263', '0264', '0265', '0266', '0267', '0268', '0269',
    '0271', '0272', '0273', '0274', '0275', '0276', '0277', '0278',
    '0281', '0282', '0283', '0284', '0285', '0286', '0287', '0288', '0289',
    '0291', '0292', '0293', '0294', '0295'
}


def validar_telefono_ve(telefono: str) -> tuple[bool, str, str]:
    if not telefono or str(telefono).strip() in ["", "-"]:
        return True, "-", ""
    val_clean = str(telefono).strip()
    val_clean = re.sub(r'^\+?58', '0', val_clean)
    val_clean = re.sub(r'[^0-9]', '', val_clean)
    if not val_clean.startswith('0') and len(val_clean) == 10:
        val_clean = '0' + val_clean
    if len(val_clean) != 11:
        return False, "", "El teléfono debe contener exactamente 11 dígitos numéricos (ej: 0414-1234567)."
    prefijo = val_clean[:4]
    if prefijo not in PREFIJOS_TELEFONICOS_VE:
        return False, "", f"El prefijo '{prefijo}' no corresponde a un código de área o telefonía móvil reconocido en Venezuela."
    formateado = f"{prefijo}-{val_clean[4:]}"
    return True, formateado, ""


def calcular_digito_verificador_rif(letra: str, digitos: str) -> int:
    bases = {'V': 4, 'E': 8, 'J': 12, 'P': 16, 'G': 20, 'C': 0}
    factores = [3, 2, 7, 6, 5, 4, 3, 2]
    suma = bases.get(letra.upper(), 0)
    for i in range(8):
        suma += int(digitos[i]) * factores[i]
    residuo = suma % 11
    digito = 11 - residuo
    if digito >= 10:
        digito = 0
    return digito


def validar_rif_venezolano(rif: str) -> tuple[bool, str, str]:
    if not isinstance(rif, str):
        return False, "", "El RIF debe ser una cadena de texto."
    limpio = re.sub(r'[\s\.]', '', rif).upper()
    regex = r'^([VEJGPC])[-]?([0-9]{1,8})[-]?([0-9])$'
    match = re.match(regex, limpio)
    if not match:
        return False, "", "Formato de RIF inválido. Debe ser L-XXXXXXXX-D, donde L es V, E, G, J, P o C (ej: J-12345678-9)."
    letra, digitos_raw, digito_ingresado = match.groups()
    digitos = digitos_raw.zfill(8)
    digito_calculado = calcular_digito_verificador_rif(letra, digitos)
    if int(digito_ingresado) != digito_calculado:
        return False, "", f"Dígito verificador incorrecto en RIF. Se esperaba {digito_calculado} pero se ingresó {digito_ingresado}."
    rif_estandarizado = f"{letra}-{digitos}-{digito_ingresado}"
    return True, rif_estandarizado, ""


def validar_pasaporte_venezolano(pasaporte: str) -> tuple[bool, str]:
    if not isinstance(pasaporte, str):
        return False, "El pasaporte debe ser una cadena de texto."
    limpio = pasaporte.strip().upper()
    if re.match(r'^[A-Z]{2}[0-9]{7}$', limpio):
        return True, ""
    return False, "Formato de pasaporte venezolano inválido. Debe ser 2 letras mayúsculas seguidas de 7 dígitos (ej: AA1234567)."


def validar_numero_militar(valor: str) -> tuple[bool, str]:
    limpio = str(valor).strip()
    if re.match(r'^[0-9]{6,8}$', limpio):
        return True, ""
    return False, "Formato de inscripción militar inválido. El número debe contener entre 6 y 8 dígitos numéricos."
