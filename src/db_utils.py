# src/db_utils.py
# ------------------------------------------------------------
# Utilidades para conectarse a PostgreSQL (origen y destino)
# usando la configuración definida en config/etl_config.yaml
# y las variables de entorno definidas en el archivo .env.
# ------------------------------------------------------------

from typing import Tuple

import psycopg2
from psycopg2 import sql

from config_loader import cargar_configuracion, obtener_password_desde_env


def crear_conexion_desde_cfg(conexion_cfg: dict):
    """
    Crea y retorna una conexión psycopg2 a PostgreSQL usando
    un diccionario de configuración que contiene:
      - host
      - port
      - database
      - user
      - password_env_var
    """
    host = conexion_cfg.get("host")
    port = conexion_cfg.get("port")
    database = conexion_cfg.get("database")
    user = conexion_cfg.get("user")
    password_env_var = conexion_cfg.get("password_env_var")

    if not all([host, port, database, user, password_env_var]):
        raise ValueError(
            "La configuración de conexión está incompleta. "
            "Revisa host, port, database, user y password_env_var."
        )

    # Obtener contraseña desde variable de entorno (no se imprime nunca)
    password = obtener_password_desde_env(password_env_var)

    # Crear conexión
    conn = psycopg2.connect(
        host=host,
        port=port,
        dbname=database,
        user=user,
        password=password,
        application_name="ETL_ABD_PROYECTO_FINAL",
    )

    # Para el ETL trabajaremos con transacciones manuales
    conn.autocommit = False
    return conn


def obtener_conexiones_origen_destino() -> Tuple[psycopg2.extensions.connection,
                                                 psycopg2.extensions.connection,
                                                 dict]:
    """
    Carga la configuración completa y retorna:
      - conexión a origen (abd_prod)
      - conexión a destino (abd_qa)
      - diccionario de configuración completa (por si se necesita)
    """
    config = cargar_configuracion()

    cfg_origen = config.get("conexion_origen")
    cfg_destino = config.get("conexion_destino")

    if cfg_origen is None or cfg_destino is None:
        raise RuntimeError(
            "No se encontraron las secciones 'conexion_origen' y/o "
            "'conexion_destino' en el archivo etl_config.yaml."
        )

    conn_origen = crear_conexion_desde_cfg(cfg_origen)
    conn_destino = crear_conexion_desde_cfg(cfg_destino)

    return conn_origen, conn_destino, config


def probar_conexion(conn, nombre_logico: str):
    """
    Ejecuta una consulta simple en la conexión dada para verificar
    que la conexión es válida.
    """
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT current_database(), current_user;")
        )
        db_name, current_user = cur.fetchone()
        print(f"[OK] Conexión a {nombre_logico}:")
        print(f"     Base de datos actual : {db_name}")
        print(f"     Usuario actual       : {current_user}")


if __name__ == "__main__":
    # Pequeña prueba manual de conexiones
    try:
        conn_origen, conn_destino, cfg = obtener_conexiones_origen_destino()

        print("=== Probando conexión a ORIGEN (Producción) ===")
        probar_conexion(conn_origen, "ORIGEN (abd_prod)")

        print("\n=== Probando conexión a DESTINO (QA) ===")
        probar_conexion(conn_destino, "DESTINO (abd_qa)")

        # Cerrar conexiones
        conn_origen.close()
        conn_destino.close()
        print("\nConexiones cerradas correctamente.")

    except Exception as e:
        print("ERROR al probar conexiones:")
        print(str(e))
