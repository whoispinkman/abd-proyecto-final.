# src/config_loader.py
# Utilidad para cargar el archivo etl_config.yaml y las variables de entorno.

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv


def cargar_configuracion(ruta_config: str = "config/etl_config.yaml") -> dict:
    """
    Carga la configuración del ETL desde un archivo YAML.
    También carga variables de entorno desde el archivo .env.
    """
    # Cargar variables de entorno desde .env (en la raíz del proyecto)
    raiz_proyecto = Path(__file__).resolve().parents[1]
    ruta_env = raiz_proyecto / ".env"
    if ruta_env.exists():
        load_dotenv(dotenv_path=ruta_env)

    ruta_yaml = raiz_proyecto / ruta_config
    if not ruta_yaml.exists():
        raise FileNotFoundError(f"No se encontró el archivo de configuración: {ruta_yaml}")

    with open(ruta_yaml, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return config


def obtener_password_desde_env(nombre_variable: str) -> str:
    """
    Obtiene una contraseña desde una variable de entorno.
    Lanza una excepción si la variable no está definida.
    """
    valor = os.getenv(nombre_variable)
    if not valor:
        raise RuntimeError(
            f"La variable de entorno {nombre_variable} no está definida. "
            "Asegúrate de configurarla en el archivo .env o en tu sistema."
        )
    return valor


if __name__ == "__main__":
    # Prueba rápida de carga
    cfg = cargar_configuracion()
    print("Configuración cargada correctamente.")
    print("Entorno:", cfg.get("entorno", {}))

    # Ejemplo: leer el nombre de la variable de entorno de la conexión de origen
    conexion_origen = cfg.get("conexion_origen", {})
    nombre_var_pw = conexion_origen.get("password_env_var")
    if nombre_var_pw:
        pw = obtener_password_desde_env(nombre_var_pw)
        print(f"Password obtenido desde variable de entorno {nombre_var_pw}: (no se muestra por seguridad)")
    else:
        print("No se definió password_env_var en conexion_origen.")
