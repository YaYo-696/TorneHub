"""Validación de RUT chileno (dígito verificador módulo 11).

Funciones puras, sin Django: se prueban en torneos/tests/test_marcas.py.
"""


def calcular_dv(cuerpo):
    """Devuelve el dígito verificador ("0".."9" o "K") de un cuerpo numérico."""
    suma = 0
    multiplicador = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * multiplicador
        multiplicador = 2 if multiplicador == 7 else multiplicador + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def normalizar_rut(texto):
    """Acepta "12.345.678-5", "12345678-5" o "123456785" y devuelve "12345678-5".

    Lanza ValueError con un mensaje en español si el RUT no es válido.
    """
    limpio = str(texto or "").replace(".", "").replace("-", "").replace(" ", "").upper()
    if len(limpio) < 2:
        raise ValueError("Ingresa un RUT, por ejemplo 12.345.678-5.")
    cuerpo, dv = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit() or not (dv.isdigit() or dv == "K"):
        raise ValueError("El RUT solo puede tener números, puntos, guion y K.")
    if len(cuerpo) < 7 or len(cuerpo) > 8:
        raise ValueError("El RUT tiene un largo inválido.")
    cuerpo = str(int(cuerpo))  # quita ceros a la izquierda
    if calcular_dv(cuerpo) != dv:
        raise ValueError("El dígito verificador del RUT no es válido.")
    return f"{cuerpo}-{dv}"
