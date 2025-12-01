-- ============================================
-- Script: 02_create_tables.sql
-- Descripción:
--   Crea las tablas de negocio (cliente, pedido,
--   detalle_pedido) en el esquema "negocio".
--   Este script debe ejecutarse en:
--     - abd_prod
--     - abd_qa
-- para que ambas BD tengan la misma estructura.
-- ============================================

-- Asegurarnos de usar el esquema negocio
SET search_path TO negocio, public;

-- ============================================
-- TABLA: cliente
-- ============================================

CREATE TABLE IF NOT EXISTS negocio.cliente (
    id_cliente          BIGSERIAL PRIMARY KEY,
    nombre              VARCHAR(100)  NOT NULL,
    apellido_paterno    VARCHAR(100)  NOT NULL,
    apellido_materno    VARCHAR(100),
    correo_electronico  VARCHAR(200)  NOT NULL UNIQUE,
    telefono            VARCHAR(20),
    direccion           TEXT,
    fecha_nacimiento    DATE,
    fecha_creacion      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    fecha_actualizacion TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE negocio.cliente IS 'Tabla de clientes. Contiene PII que será enmascarada en la BD de QA.';
COMMENT ON COLUMN negocio.cliente.nombre IS 'PII: será enmascarada (sustitución sintética).';
COMMENT ON COLUMN negocio.cliente.apellido_paterno IS 'PII: será enmascarada (sustitución sintética).';
COMMENT ON COLUMN negocio.cliente.apellido_materno IS 'PII: será enmascarada (sustitución sintética).';
COMMENT ON COLUMN negocio.cliente.correo_electronico IS 'PII: será enmascarada con técnica determinista (hash / pseudoanonimización).';
COMMENT ON COLUMN negocio.cliente.telefono IS 'PII: será enmascarada manteniendo el formato del teléfono.';
COMMENT ON COLUMN negocio.cliente.direccion IS 'PII: será enmascarada (redacción o sustitución).';
COMMENT ON COLUMN negocio.cliente.fecha_nacimiento IS 'PII: podrá ser generalizada o enmascarada si se requiere.';

-- Índice para cargas incrementales
CREATE INDEX IF NOT EXISTS idx_cliente_fecha_actualizacion
    ON negocio.cliente (fecha_actualizacion);


-- ============================================
-- TABLA: pedido
-- ============================================

CREATE TABLE IF NOT EXISTS negocio.pedido (
    id_pedido           BIGSERIAL PRIMARY KEY,
    id_cliente          BIGINT        NOT NULL,
    fecha_pedido        DATE          NOT NULL,
    total               NUMERIC(12,2) NOT NULL,
    estado              VARCHAR(20)   NOT NULL DEFAULT 'PENDIENTE',
    fecha_creacion      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    fecha_actualizacion TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_pedido_cliente
        FOREIGN KEY (id_cliente)
        REFERENCES negocio.cliente (id_cliente)
);

COMMENT ON TABLE negocio.pedido IS 'Pedidos realizados por los clientes.';
COMMENT ON COLUMN negocio.pedido.id_cliente IS 'Llave foránea a cliente.id_cliente.';

-- Índices para joins y cargas incrementales
CREATE INDEX IF NOT EXISTS idx_pedido_id_cliente
    ON negocio.pedido (id_cliente);

CREATE INDEX IF NOT EXISTS idx_pedido_fecha_actualizacion
    ON negocio.pedido (fecha_actualizacion);


-- ============================================
-- TABLA: detalle_pedido
-- ============================================

CREATE TABLE IF NOT EXISTS negocio.detalle_pedido (
    id_detalle          BIGSERIAL PRIMARY KEY,
    id_pedido           BIGINT        NOT NULL,
    producto            VARCHAR(150)  NOT NULL,
    cantidad            INTEGER       NOT NULL CHECK (cantidad > 0),
    precio_unitario     NUMERIC(12,2) NOT NULL CHECK (precio_unitario >= 0),
    subtotal            NUMERIC(12,2) NOT NULL,
    fecha_creacion      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    fecha_actualizacion TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_detalle_pedido
        FOREIGN KEY (id_pedido)
        REFERENCES negocio.pedido (id_pedido)
);

COMMENT ON TABLE negocio.detalle_pedido IS 'Detalles de cada pedido (líneas de productos).';

-- Índices para joins y cargas incrementales
CREATE INDEX IF NOT EXISTS idx_detalle_id_pedido
    ON negocio.detalle_pedido (id_pedido);

CREATE INDEX IF NOT EXISTS idx_detalle_fecha_actualizacion
    ON negocio.detalle_pedido (fecha_actualizacion);
