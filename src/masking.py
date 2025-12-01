# src/masking.py
# ------------------------------------------------------------
# Funciones de enmascaramiento / anonimización de datos PII.
# Las reglas se definen de forma genérica para poder aplicar
# las técnicas configuradas en config/etl_config.yaml.
# ------------------------------------------------------------

import os
import hashlib
import random
from datetime import date, datetime
from typing import Any, Optional

from config_loader import cargar_configuracion
from dotenv import load_dotenv
from pathlib import Path

# ------------------------------------------------------------
# Carga de configuración y variables de entorno
# ------------------------------------------------------------

# Asegurarnos de cargar .env (por si se usa masking.py de forma directa)
RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
RUTA_ENV = RAIZ_PROYECTO / ".env"
if RUTA_ENV.exists():
    load_dotenv(RUTA_ENV)

CONFIG = cargar_configuracion()
CFG_ENM = CONFIG.get("enmascaramiento", {}) or {}

SALT_ENV_VAR = CFG_ENM.get("salt_env_var", "MASKING_SALT")
ALGORITMO_HASH = CFG_ENM.get("algoritmo_hash", "sha256")
REGLAS_CFG = CFG_ENM.get("reglas", {}) or {}

DOMINIO_SINTETICO_CORREO = (
    REGLAS_CFG.get("hash_correo", {}).get("dominio_sintetico", "masked.local")
)

SALT = os.getenv(SALT_ENV_VAR)

if not SALT:
    raise RuntimeError(
        f"La variable de entorno {SALT_ENV_VAR} no está definida. "
        "Configura MASKING_SALT en el archivo .env."
    )

# Catálogos simples de nombres y apellidos ficticios
NOMBRES_FICTICIOS = [
    "Valeria", "Diego", "Camila", "Sebastián", "Lucía",
    "Andrés", "Sofía", "Emilio", "Natalia", "Javier",
    "Mariana", "Fernando"
]

APELLIDOS_FICTICIOS = [
    "Torres", "Rojas", "Mendoza", "Castañeda", "Luna",
    "Ramírez", "Flores", "Ríos", "Reyes", "González",
    "Pérez", "Hernández"
]


# ------------------------------------------------------------
# Funciones auxiliares
# ------------------------------------------------------------

def hash_deterministico(texto: str, salt: str, algoritmo: str = "sha256") -> str:
    """
    Aplica un hash determinista a 'texto' usando la 'salt' indicada.
    Retorna el hash en formato hexadecimal.
    """
    if texto is None:
        return ""
    base = f"{salt}|{texto}".encode("utf-8")

    algoritmo = algoritmo.lower()
    if algoritmo == "sha256":
        return hashlib.sha256(base).hexdigest()
    elif algoritmo == "sha1":
        return hashlib.sha1(base).hexdigest()
    elif algoritmo == "md5":
        return hashlib.md5(base).hexdigest()
    else:
        # Por simplicidad, caemos a sha256 si se especifica algo raro
        return hashlib.sha256(base).hexdigest()


def _elegir_de_lista_deterministico(valor_original: Optional[str], lista: list[str]) -> str:
    """
    Elige un valor de la lista de forma determinista a partir
    del valor_original y la SALT.
    """
    if not lista:
        return ""

    base = (valor_original or "").strip()
    if not base:
        # Si no tenemos nada de base, devolvemos el primer elemento
        return lista[0]

    h = hash_deterministico(base, SALT, ALGORITMO_HASH)
    # Tomamos algunos caracteres del hash y los convertimos a entero
    idx = int(h[:8], 16) % len(lista)
    return lista[idx]


# ------------------------------------------------------------
# Reglas de enmascaramiento concretas
# ------------------------------------------------------------

def enmascarar_correo(correo: Optional[str]) -> Optional[str]:
    """
    Aplica pseudonimización determinista al correo.
    Mismo correo de entrada -> mismo correo enmascarado de salida.
    """
    if correo is None:
        return None

    correo = correo.strip()
    if not correo:
        return correo

    # Normalizamos a minúsculas para que el hash sea consistente
    correo_normalizado = correo.lower()
    h = hash_deterministico(correo_normalizado, SALT, ALGORITMO_HASH)
    local_part = "usr_" + h[:10]  # tomamos sólo 10 caracteres del hash
    correo_enmascarado = f"{local_part}@{DOMINIO_SINTETICO_CORREO}"
    return correo_enmascarado


def enmascarar_telefono_formato(telefono: Optional[str]) -> Optional[str]:
    """
    Preserva el formato del teléfono (caracteres no numéricos),
    pero sustituye todos los dígitos por otros generados de forma
    determinista.
    """
    if telefono is None:
        return None

    texto = str(telefono)
    digitos = [c for c in texto if c.isdigit()]

    if not digitos:
        # Si no hay dígitos, devolvemos el texto tal cual
        return texto

    # Generamos nuevos dígitos de forma determinista usando SALT + teléfono
    base = SALT + texto
    h = hashlib.sha256(base.encode("utf-8")).hexdigest()

    rnd = random.Random(h)  # semilla determinista
    nuevos_digitos = [str(rnd.randint(0, 9)) for _ in range(len(digitos))]

    resultado_chars = []
    idx_digito = 0
    for c in texto:
        if c.isdigit():
            resultado_chars.append(nuevos_digitos[idx_digito])
            idx_digito += 1
        else:
            resultado_chars.append(c)

    return "".join(resultado_chars)


def enmascarar_nombre_sintetico(nombre: Optional[str]) -> Optional[str]:
    """
    Sustitución sintética de nombres propios usando un catálogo
    de nombres ficticios y selección determinista.
    """
    if nombre is None:
        return None
    return _elegir_de_lista_deterministico(nombre, NOMBRES_FICTICIOS)


def enmascarar_apellido_sintetico(apellido: Optional[str]) -> Optional[str]:
    """
    Sustitución sintética de apellidos usando un catálogo de
    apellidos ficticios y selección determinista.
    """
    if apellido is None:
        return None
    return _elegir_de_lista_deterministico(apellido, APELLIDOS_FICTICIOS)


def enmascarar_direccion(direccion: Optional[str]) -> Optional[str]:
    """
    Redacción / sustitución de dirección.
    No intentamos conservar estructura, solo indicamos que la
    dirección ha sido enmascarada.
    """
    if direccion is None:
        return None
    return "DIRECCION_ENMASCARADA"


def enmascarar_fecha_generalizada(valor: Any) -> Any:
    """
    Generalización de fecha: conservamos solamente el año
    y fijamos mes y día a 01-01.
    Acepta:
      - date
      - datetime
      - str con formato 'YYYY-MM-DD'
    Devuelve:
      - date con año original y mes/día = 1
      - None si no se puede interpretar
    """
    if valor is None:
        return None

    # Si es datetime, lo convertimos a date
    if isinstance(valor, datetime):
        valor = valor.date()

    if isinstance(valor, date):
        return date(valor.year, 1, 1)

    if isinstance(valor, str):
        try:
            d = date.fromisoformat(valor)
            return date(d.year, 1, 1)
        except ValueError:
            # No pudimos parsear la fecha, la enmascaramos como NULL
            return None

    # Tipo no soportado: devolvemos None para no romper
    return None


# ------------------------------------------------------------
# Función genérica para aplicar reglas por nombre
# ------------------------------------------------------------

def aplicar_regla_enmascaramiento(nombre_regla: str, valor: Any) -> Any:
    """
    Aplica la regla de enmascaramiento indicada por nombre_regla
    al valor dado.
    Las reglas esperadas son:
      - "sustitucion_nombre"
      - "sustitucion_apellido"
      - "hash_correo"
      - "formato_telefono"
      - "redaccion_direccion"
      - "generalizacion_fecha"
    Si la regla no se reconoce, devuelve el valor original.
    Además:
      - Si el valor es None, siempre se devuelve None.
    """
    if valor is None:
        return None

    if nombre_regla == "sustitucion_nombre":
        return enmascarar_nombre_sintetico(valor)

    if nombre_regla == "sustitucion_apellido":
        return enmascarar_apellido_sintetico(valor)

    if nombre_regla == "hash_correo":
        return enmascarar_correo(valor)

    if nombre_regla == "formato_telefono":
        return enmascarar_telefono_formato(valor)

    if nombre_regla == "redaccion_direccion":
        return enmascarar_direccion(valor)

    if nombre_regla == "generalizacion_fecha":
        return enmascarar_fecha_generalizada(valor)

    # Regla desconocida: no modificamos el valor
    return valor


# ------------------------------------------------------------
# Pruebas rápidas manuales (no son las unitarias formales)
# ------------------------------------------------------------

if __name__ == "__main__":
    print("=== Pruebas rápidas de enmascaramiento ===\n")

    correo_orig = "ana.garcia@example.com"
    print("Correo original    :", correo_orig)
    print("Correo enmascarado :", enmascarar_correo(correo_orig))
    print()

    tel_orig = "55-1234-5678"
    print("Teléfono original    :", tel_orig)
    print("Teléfono enmascarado :", enmascarar_telefono_formato(tel_orig))
    print()

    nombre_orig = "Ana"
    ape_pat_orig = "Garcia"
    ape_mat_orig = "Lopez"
    print("Nombre original   :", nombre_orig, ape_pat_orig, ape_mat_orig)
    print("Nombre enmascarado:",
          enmascarar_nombre_sintetico(nombre_orig),
          enmascarar_apellido_sintetico(ape_pat_orig),
          enmascarar_apellido_sintetico(ape_mat_orig))
    print()

    dir_orig = "Av Reforma 123, Ciudad de Mexico"
    print("Dirección original    :", dir_orig)
    print("Dirección enmascarada :", enmascarar_direccion(dir_orig))
    print()

    fecha_orig = "1995-03-12"
    print("Fecha original         :", fecha_orig)
    print("Fecha enmascarada (Y-01-01):", enmascarar_fecha_generalizada(fecha_orig))
    print()
