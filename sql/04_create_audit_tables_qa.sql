-- ============================================================
-- Script: 04_create_audit_tables_qa.sql
-- Descripción:
--   Crea las tablas de auditoría del ETL en la base abd_qa:
--     - negocio.ejecucion_etl
--     - negocio.log_detalle_etl
-- ============================================================

SET search_path TO negocio, public;

-- ============================================================
-- Tabla: ejecucion_etl
-- ------------------------------------------------------------
-- Una fila por ejecución completa del ETL (full/incremental/dry_run)
-- ============================================================

CREATE TABLE IF NOT EXISTS negocio.ejecucion_etl (
    id_ejecucion               BIGSERIAL PRIMARY KEY,
    fecha_inicio               TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    fecha_fin                  TIMESTAMPTZ,
    estado                     VARCHAR(20) NOT NULL,  -- EN_PROCESO, OK, ERROR
    modo                       VARCHAR(20) NOT NULL,  -- full, incremental, dry_run
    entorno                    VARCHAR(100) NOT NULL, -- ej. "PROD_A_QA_VENTAS"
    descripcion                TEXT,
    total_tablas               INTEGER NOT NULL DEFAULT 0,
    total_registros_leidos     BIGINT  NOT NULL DEFAULT 0,
    total_registros_escritos   BIGINT  NOT NULL DEFAULT 0,
    total_registros_fallidos   BIGINT  NOT NULL DEFAULT 0,
    mensaje_error              TEXT
);

CREATE INDEX IF NOT EXISTS idx_ejecucion_etl_fecha_inicio
    ON negocio.ejecucion_etl (fecha_inicio);

CREATE INDEX IF NOT EXISTS idx_ejecucion_etl_estado
    ON negocio.ejecucion_etl (estado);


-- ============================================================
-- Tabla: log_detalle_etl
-- ------------------------------------------------------------
-- Una fila por tabla procesada en cada ejecución del ETL.
-- ============================================================

CREATE TABLE IF NOT EXISTS negocio.log_detalle_etl (
    id_log                     BIGSERIAL PRIMARY KEY,
    id_ejecucion               BIGINT NOT NULL,
    tabla_origen               TEXT   NOT NULL,
    tabla_destino              TEXT   NOT NULL,
    tipo_carga                 VARCHAR(20) NOT NULL,   -- full o incremental (efectivo)
    campo_watermark            TEXT,
    watermark_desde            TIMESTAMPTZ,
    watermark_hasta            TIMESTAMPTZ,
    registros_leidos           BIGINT NOT NULL DEFAULT 0,
    registros_escritos         BIGINT NOT NULL DEFAULT 0,
    registros_fallidos         BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT fk_log_ejecucion
        FOREIGN KEY (id_ejecucion)
        REFERENCES negocio.ejecucion_etl (id_ejecucion)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_log_detalle_tabla_origen
    ON negocio.log_detalle_etl (tabla_origen);

CREATE INDEX IF NOT EXISTS idx_log_detalle_watermark
    ON negocio.log_detalle_etl (campo_watermark, watermark_hasta);
