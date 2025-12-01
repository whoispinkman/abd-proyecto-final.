# src/etl_logic.py
# ------------------------------------------------------------
# Lógica principal del ETL:
#   - Lee configuración desde etl_config.yaml
#   - Obtiene conexiones a abd_prod (origen) y abd_qa (destino)
#   - Ejecuta cargas full / incrementales / dry_run
#   - Aplica reglas de enmascaramiento por columna
#   - Registra auditoría en abd_qa (ejecucion_etl, log_detalle_etl)
#   - Implementa reintentos por tabla ante errores de BD
# ------------------------------------------------------------

from typing import Any, Dict, List, Optional
from datetime import datetime
import time

import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from config_loader import cargar_configuracion
from db_utils import obtener_conexiones_origen_destino
from masking import aplicar_regla_enmascaramiento


# ------------------------------------------------------------
# Funciones auxiliares de auditoría
# ------------------------------------------------------------

def _iniciar_ejecucion_etl(conn_destino, entorno: str, modo: str, total_tablas: int) -> int:
    """
    Inserta un registro en negocio.ejecucion_etl y devuelve id_ejecucion.
    Se hace un commit después de esta inserción para que la ejecución
    exista incluso si más adelante hay errores de datos.
    """
    descripcion = f"Ejecución ETL iniciada en modo '{modo}'."
    with conn_destino.cursor() as cur:
        cur.execute(
            """
            INSERT INTO negocio.ejecucion_etl (
                fecha_inicio,
                estado,
                modo,
                entorno,
                descripcion,
                total_tablas
            )
            VALUES (NOW(), %s, %s, %s, %s, %s)
            RETURNING id_ejecucion;
            """,
            ("EN_PROCESO", modo, entorno, descripcion, total_tablas),
        )
        id_ejecucion = cur.fetchone()[0]
    # El commit se hará desde ejecutar_etl
    return id_ejecucion


def _finalizar_ejecucion_etl(conn_destino,
                             id_ejecucion: int,
                             estado: str,
                             totales: Dict[str, int]) -> None:
    """
    Actualiza el registro de ejecucion_etl al finalizar correctamente.
    """
    with conn_destino.cursor() as cur:
        cur.execute(
            """
            UPDATE negocio.ejecucion_etl
               SET fecha_fin = NOW(),
                   estado = %s,
                   total_registros_leidos   = %s,
                   total_registros_escritos = %s,
                   total_registros_fallidos = %s
             WHERE id_ejecucion = %s;
            """,
            (
                estado,
                totales.get("leidos", 0),
                totales.get("escritos", 0),
                totales.get("fallidos", 0),
                id_ejecucion,
            ),
        )


def _marcar_ejecucion_error(conn_destino,
                            id_ejecucion: int,
                            mensaje_error: str) -> None:
    """
    Marca la ejecución como ERROR y guarda el mensaje de error.
    """
    with conn_destino.cursor() as cur:
        cur.execute(
            """
            UPDATE negocio.ejecucion_etl
               SET fecha_fin = NOW(),
                   estado = 'ERROR',
                   mensaje_error = %s
             WHERE id_ejecucion = %s;
            """,
            (mensaje_error[:1000], id_ejecucion),
        )


def _registrar_log_detalle(conn_destino,
                           id_ejecucion: int,
                           tabla_cfg: Dict[str, Any],
                           tipo_carga_efectivo: str,
                           resumen_tabla: Dict[str, Any]) -> None:
    """
    Registra una fila en negocio.log_detalle_etl para la tabla procesada.
    """
    tabla_origen = tabla_cfg.get("origen")
    tabla_destino = tabla_cfg.get("destino")
    campo_watermark = tabla_cfg.get("campo_watermark")

    with conn_destino.cursor() as cur:
        cur.execute(
            """
            INSERT INTO negocio.log_detalle_etl (
                id_ejecucion,
                tabla_origen,
                tabla_destino,
                tipo_carga,
                campo_watermark,
                watermark_desde,
                watermark_hasta,
                registros_leidos,
                registros_escritos,
                registros_fallidos
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                id_ejecucion,
                tabla_origen,
                tabla_destino,
                tipo_carga_efectivo,
                campo_watermark,
                resumen_tabla.get("watermark_desde"),
                resumen_tabla.get("watermark_hasta"),
                resumen_tabla.get("registros_leidos", 0),
                resumen_tabla.get("registros_escritos", 0),
                resumen_tabla.get("registros_fallidos", 0),
            ),
        )


def _obtener_ultimo_watermark(conn_destino,
                              tabla_origen: str,
                              campo_watermark: Optional[str]) -> Optional[datetime]:
    """
    Obtiene el último valor de watermark_hasta registrado para la tabla_origen
    y el campo_watermark indicados, a partir de negocio.log_detalle_etl.
    Sirve como punto de partida para cargas incrementales.
    """
    if not campo_watermark:
        return None

    with conn_destino.cursor() as cur:
        cur.execute(
            """
            SELECT MAX(watermark_hasta)
              FROM negocio.log_detalle_etl
             WHERE tabla_origen = %s
               AND campo_watermark = %s;
            """,
            (tabla_origen, campo_watermark),
        )
        row = cur.fetchone()
        if row and row[0] is not None:
            return row[0]
    return None


# ------------------------------------------------------------
# Funciones de procesamiento por tabla
# ------------------------------------------------------------

def _construir_sentencia_upsert(tabla_destino: str,
                                columnas: List[str],
                                llave_primaria: List[str]) -> sql.SQL:
    """
    Construye una sentencia INSERT ... ON CONFLICT ... DO UPDATE
    genérica para la tabla de destino indicada.
    """
    esquema, nombre_tabla = tabla_destino.split(".", 1)

    cols_ident = [sql.Identifier(c) for c in columnas]
    placeholders = [sql.Placeholder(c) for c in columnas]

    pk_ident = [sql.Identifier(pk) for pk in llave_primaria]

    columnas_update = [c for c in columnas if c not in llave_primaria]
    if columnas_update:
        updates = [
            sql.SQL("{col} = EXCLUDED.{col}").format(col=sql.Identifier(c))
            for c in columnas_update
        ]
        updates_sql = sql.SQL(", ").join(updates)
        on_conflict_sql = sql.SQL("ON CONFLICT ({pk}) DO UPDATE SET {updates}").format(
            pk=sql.SQL(", ").join(pk_ident),
            updates=updates_sql,
        )
    else:
        on_conflict_sql = sql.SQL("ON CONFLICT ({pk}) DO NOTHING").format(
            pk=sql.SQL(", ").join(pk_ident)
        )

    query = sql.SQL(
        """
        INSERT INTO {esquema}.{tabla} ({cols})
        VALUES ({values})
        {on_conflict};
        """
    ).format(
        esquema=sql.Identifier(esquema),
        tabla=sql.Identifier(nombre_tabla),
        cols=sql.SQL(", ").join(cols_ident),
        values=sql.SQL(", ").join(placeholders),
        on_conflict=on_conflict_sql,
    )

    return query


def _enmascarar_registro(registro: Dict[str, Any],
                         columnas_cfg: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Recibe un registro (dict) leído de la BD de origen y devuelve
    un nuevo dict con las columnas enmascaradas según la config.
    """
    resultado = {}
    for col_cfg in columnas_cfg:
        nombre_col = col_cfg["nombre"]
        enmascarar = col_cfg.get("enmascarar", False)
        regla = col_cfg.get("regla_enmascaramiento")
        valor_original = registro.get(nombre_col)

        if enmascarar and regla:
            valor_nuevo = aplicar_regla_enmascaramiento(regla, valor_original)
        else:
            valor_nuevo = valor_original

        resultado[nombre_col] = valor_nuevo

    return resultado


def _procesar_tabla_dry_run(conn_origen,
                            conn_destino,
                            tabla_cfg: Dict[str, Any],
                            tipo_carga_efectivo: str,
                            batch_size: int) -> Dict[str, Any]:
    """
    Simulación (dry_run): solo cuenta cuántos registros se procesarían
    para la tabla dada. NO modifica la BD de destino.
    """
    tabla_origen = tabla_cfg["origen"]
    campo_watermark = tabla_cfg.get("campo_watermark")

    watermark_desde = None
    if tipo_carga_efectivo == "incremental" and campo_watermark:
        watermark_desde = _obtener_ultimo_watermark(conn_destino, tabla_origen, campo_watermark)

    esquema, nombre_tabla = tabla_origen.split(".", 1)

    params = []
    where_sql = sql.SQL("")

    if tipo_carga_efectivo == "incremental" and campo_watermark and watermark_desde is not None:
        where_sql = sql.SQL("WHERE {campo} > %s").format(
            campo=sql.Identifier(campo_watermark)
        )
        params.append(watermark_desde)

    query = sql.SQL("SELECT COUNT(*) FROM {esquema}.{tabla} {where_clause};").format(
        esquema=sql.Identifier(esquema),
        tabla=sql.Identifier(nombre_tabla),
        where_clause=where_sql,
    )

    with conn_origen.cursor() as cur:
        cur.execute(query, params)
        total = cur.fetchone()[0]

    print(f"[DRY RUN] Tabla {tabla_origen} ({tipo_carga_efectivo}): se procesarían {total} registros.")

    resumen = {
        "registros_leidos": total,
        "registros_escritos": 0,
        "registros_fallidos": 0,
        "watermark_desde": watermark_desde,
        "watermark_hasta": None,
    }
    return resumen


def _procesar_tabla_real(conn_origen,
                         conn_destino,
                         tabla_cfg: Dict[str, Any],
                         tipo_carga_efectivo: str,
                         batch_size: int) -> Dict[str, Any]:
    """
    Procesa una tabla en modo real (NO dry_run):
      - FULL: truncar destino y cargar todo.
      - INCREMENTAL: cargar solo registros con fecha_actualizacion > último watermark.
    """
    tabla_origen = tabla_cfg["origen"]
    tabla_destino = tabla_cfg["destino"]
    campo_watermark = tabla_cfg.get("campo_watermark")
    llave_primaria = tabla_cfg.get("llave_primaria", [])
    columnas_cfg = tabla_cfg.get("columnas", [])
    columnas = [c["nombre"] for c in columnas_cfg]

    registros_leidos = 0
    registros_escritos = 0
    registros_fallidos = 0
    watermark_desde = None
    watermark_hasta = None

    # FULL: truncar la tabla destino (con CASCADE para respetar FKs)
    if tipo_carga_efectivo == "full":
        esquema_dest, nombre_dest = tabla_destino.split(".", 1)
        with conn_destino.cursor() as cur:
            cur.execute(
                sql.SQL("TRUNCATE TABLE {esquema}.{tabla} CASCADE;").format(
                    esquema=sql.Identifier(esquema_dest),
                    tabla=sql.Identifier(nombre_dest),
                )
            )
        print(f"[FULL] Tabla destino {tabla_destino} truncada (CASCADE).")

    # INCREMENTAL: calcular watermark_desde a partir de log_detalle_etl
    if tipo_carga_efectivo == "incremental" and campo_watermark:
        watermark_desde = _obtener_ultimo_watermark(conn_destino, tabla_origen, campo_watermark)

    # Construir SELECT de origen
    esquema_orig, nombre_orig = tabla_origen.split(".", 1)
    params = []
    where_sql = sql.SQL("")

    if tipo_carga_efectivo == "incremental" and campo_watermark and watermark_desde is not None:
        where_sql = sql.SQL("WHERE {campo} > %s").format(
            campo=sql.Identifier(campo_watermark)
        )
        params.append(watermark_desde)

    query_select = sql.SQL("SELECT {cols} FROM {esq}.{tbl} {where_clause};").format(
        cols=sql.SQL(", ").join(sql.Identifier(c) for c in columnas),
        esq=sql.Identifier(esquema_orig),
        tbl=sql.Identifier(nombre_orig),
        where_clause=where_sql,
    )

    # Construir la sentencia de UPSERT para el destino
    sentencia_upsert = _construir_sentencia_upsert(tabla_destino, columnas, llave_primaria)

    with conn_origen.cursor(cursor_factory=RealDictCursor) as cur_origen:
        cur_origen.execute(query_select, params)

        buffer_filas: List[Dict[str, Any]] = []

        while True:
            filas = cur_origen.fetchmany(batch_size)
            if not filas:
                break

            for fila in filas:
                registros_leidos += 1

                # Enmascarar según config
                fila_enmascarada = _enmascarar_registro(fila, columnas_cfg)
                buffer_filas.append(fila_enmascarada)

                # Actualizar watermark_hasta
                if campo_watermark and fila.get(campo_watermark) is not None:
                    valor_wm = fila[campo_watermark]
                    if watermark_hasta is None or valor_wm > watermark_hasta:
                        watermark_hasta = valor_wm

                # Si llegamos al tamaño de batch, escribimos en destino
                if len(buffer_filas) >= batch_size:
                    _insertar_lote(conn_destino, sentencia_upsert, buffer_filas)
                    registros_escritos += len(buffer_filas)
                    buffer_filas.clear()

        # Insertar lo que quede en el buffer
        if buffer_filas:
            _insertar_lote(conn_destino, sentencia_upsert, buffer_filas)
            registros_escritos += len(buffer_filas)
            buffer_filas.clear()

    print(
        f"[REAL] Tabla {tabla_origen} ({tipo_carga_efectivo}): "
        f"leídos={registros_leidos}, escritos={registros_escritos}"
    )

    resumen = {
        "registros_leidos": registros_leidos,
        "registros_escritos": registros_escritos,
        "registros_fallidos": registros_fallidos,
        "watermark_desde": watermark_desde,
        "watermark_hasta": watermark_hasta,
    }
    return resumen


def _insertar_lote(conn_destino,
                   sentencia_upsert: sql.SQL,
                   filas: List[Dict[str, Any]]) -> None:
    """
    Inserta un lote de filas usando la sentencia de UPSERT proporcionada.
    """
    if not filas:
        return

    with conn_destino.cursor() as cur:
        cur.executemany(sentencia_upsert, filas)


def procesar_tabla(conn_origen,
                   conn_destino,
                   tabla_cfg: Dict[str, Any],
                   modo: str,
                   batch_size: int,
                   max_reintentos: int,
                   espera_reintentos: int) -> Dict[str, Any]:
    """
    Procesa una tabla según el modo global (full / incremental / dry_run)
    y la configuración específica de la tabla.
    Implementa reintentos ante errores de base de datos.
    """
    nombre_logico = tabla_cfg.get("nombre_logico", tabla_cfg.get("origen"))
    tabla_origen = tabla_cfg["origen"]
    tipo_carga_cfg = tabla_cfg.get("tipo_carga", "incremental")

    # Determinar el tipo de carga efectivo para esta tabla
    if modo == "full":
        tipo_carga_efectivo = "full"
    elif modo == "incremental":
        tipo_carga_efectivo = tipo_carga_cfg
    elif modo == "dry_run":
        tipo_carga_efectivo = tipo_carga_cfg
    else:
        raise ValueError(f"Modo de ejecución desconocido: {modo}")

    intentos = 0

    while True:
        try:
            print(f"\n--- Procesando tabla: {nombre_logico} ({tabla_origen}) ---")
            print(f"Modo global: {modo} | Tipo de carga efectivo: {tipo_carga_efectivo} | Intento: {intentos + 1}")

            if modo == "dry_run":
                resumen = _procesar_tabla_dry_run(
                    conn_origen,
                    conn_destino,
                    tabla_cfg,
                    tipo_carga_efectivo,
                    batch_size,
                )
            else:
                resumen = _procesar_tabla_real(
                    conn_origen,
                    conn_destino,
                    tabla_cfg,
                    tipo_carga_efectivo,
                    batch_size,
                )

            return resumen

        except psycopg2.Error as e:
            # Errores de base de datos: aplicamos reintentos
            intentos += 1
            print(f"[ERROR BD] Tabla {tabla_origen} intento {intentos}: {e}")

            if intentos >= max_reintentos:
                print(f"[ERROR BD] Se alcanzó el máximo de reintentos ({max_reintentos}) para la tabla {tabla_origen}.")
                # Re-lanzamos para que la ejecución global lo trate como fallo
                raise

            print(f"[REINTENTO] Reintentando tabla {tabla_origen} en {espera_reintentos} segundos...")
            # Revertimos cualquier cambio pendiente en destino para esta tabla
            try:
                conn_destino.rollback()
            except Exception:
                pass

            time.sleep(espera_reintentos)

        except Exception:
            # Errores lógicos u otros no se reintentan, se relanzan
            raise


# ------------------------------------------------------------
# Función pública: ejecutar_etl
# ------------------------------------------------------------

def ejecutar_etl(modo: Optional[str] = None,
                 batch_size_override: Optional[int] = None) -> None:

    """
    Punto de entrada para ejecutar el ETL.
    modo:
      - "full"        : hace TRUNCATE+reload de todas las tablas.
      - "incremental" : usa watermarks para cargar solo cambios.
      - "dry_run"     : no modifica la BD destino, solo cuenta registros.
      - None          : usa el modo por defecto de etl_config.yaml.
    """
    config = cargar_configuracion()
    entorno_cfg = config.get("entorno", {})
    entorno_nombre = entorno_cfg.get("nombre", "ENTORNO_DESCONOCIDO")
    modo_default = entorno_cfg.get("modo_ejecucion_default", "incremental").lower()

    if modo is None:
        modo = modo_default
    modo = modo.lower()

    if modo not in ("full", "incremental", "dry_run"):
        raise ValueError("Modo de ejecución inválido. Usa: full, incremental o dry_run.")

    tablas_cfg = config.get("tablas", [])
    if not tablas_cfg:
        raise RuntimeError("No hay tablas configuradas en el archivo etl_config.yaml.")

    etl_cfg = config.get("etl", {}) or {}
    batch_size_cfg = etl_cfg.get("batch_size", 1000)
    # Si se envía un batch_size por parámetro, lo usamos;
    # si no, usamos el del YAML.
    if batch_size_override is not None and batch_size_override > 0:
        batch_size = batch_size_override
    else:
        batch_size = batch_size_cfg
    max_reintentos = etl_cfg.get("max_reintentos", 3)
    espera_reintentos = etl_cfg.get("esperar_entre_reintentos_segundos", 2)

    print("========================================")
    print(f" Iniciando ETL - Entorno: {entorno_nombre}")
    print(f" Modo de ejecución: {modo}")
    print(f" Batch size: {batch_size} | Reintentos por tabla: {max_reintentos}")
    print("========================================")

    conn_origen, conn_destino, _ = obtener_conexiones_origen_destino()

    id_ejecucion: Optional[int] = None
    totales = {"leidos": 0, "escritos": 0, "fallidos": 0}

    try:
        # En dry_run no escribimos auditoría ni datos en destino.
        if modo != "dry_run":
            id_ejecucion = _iniciar_ejecucion_etl(
                conn_destino,
                entorno_nombre,
                modo,
                total_tablas=len(tablas_cfg),
            )
            conn_destino.commit()  # confirmamos la creación de la ejecución

        for tabla_cfg in tablas_cfg:
            # Procesamos la tabla con reintentos
            resumen_tabla = procesar_tabla(
                conn_origen,
                conn_destino,
                tabla_cfg,
                modo,
                batch_size,
                max_reintentos,
                espera_reintentos,
            )

            totales["leidos"] += resumen_tabla.get("registros_leidos", 0)
            totales["escritos"] += resumen_tabla.get("registros_escritos", 0)
            totales["fallidos"] += resumen_tabla.get("registros_fallidos", 0)

            # Registrar detalle de auditoría solo si no es dry_run
            if modo != "dry_run" and id_ejecucion is not None:
                tipo_carga_cfg = tabla_cfg.get("tipo_carga", "incremental")
                tipo_carga_efectivo = "full" if modo == "full" else tipo_carga_cfg

                _registrar_log_detalle(conn_destino, id_ejecucion, tabla_cfg, tipo_carga_efectivo, resumen_tabla)
                conn_destino.commit()  # confirmamos datos y log de esta tabla

        if modo != "dry_run" and id_ejecucion is not None:
            _finalizar_ejecucion_etl(conn_destino, id_ejecucion, "OK", totales)
            conn_destino.commit()

        print("\nETL completado correctamente.")
        if modo != "dry_run":
            print(f"Total leídos   : {totales['leidos']}")
            print(f"Total escritos : {totales['escritos']}")
            print(f"Total fallidos : {totales['fallidos']}")

    except Exception as e:
        print("\nERROR en la ejecución del ETL:")
        print(str(e))

        if modo != "dry_run" and id_ejecucion is not None:
            try:
                conn_destino.rollback()  # revertimos cualquier cambio pendiente
            except Exception:
                pass

            try:
                _marcar_ejecucion_error(conn_destino, id_ejecucion, str(e))
                conn_destino.commit()
            except Exception as e2:
                print("Error adicional al registrar el fallo en ejecucion_etl:", e2)

    finally:
        conn_origen.close()
        conn_destino.close()
        print("Conexiones cerradas.")
