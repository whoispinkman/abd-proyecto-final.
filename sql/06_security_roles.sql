-- ============================================================
-- 06_security_roles.sql
-- Seguridad y roles para el proyecto ABD
-- IMPORTANTE:
--   1) Ejecutar conectado como superusuario (por ejemplo "postgres").
--   2) Ejecutar PRIMERO en la BD "abd_prod"
--   3) Ejecutar DESPUÉS en la BD "abd_qa"
-- ============================================================

-- ============================================================
-- 1. Crear roles lógicos (Developer y Operator)
--    (Estos roles se crean a nivel instancia)
-- ============================================================

-- NOTA: Cambia 'DEV_PASSWORD' y 'OPERATOR_PASSWORD' por contraseñas reales
-- que luego usarás en tu archivo .env.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'abd_dev'
    ) THEN
        CREATE ROLE abd_dev
            LOGIN
            PASSWORD 'AbdDev2025';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'abd_operator'
    ) THEN
        CREATE ROLE abd_operator
            LOGIN
            PASSWORD 'AbdOp2025';
    END IF;
END;
$$;

-- ============================================================
-- 2. Otorgar privilegios en la base de datos actual
--    Este bloque se aplicará a la BD donde ejecutes el script.
--    (Primero abd_prod, luego abd_qa)
-- ============================================================

-- Permitir conexión a la BD actual
GRANT CONNECT ON DATABASE current_database() TO abd_dev, abd_operator;

-- Usar el esquema negocio (debe existir)
GRANT USAGE ON SCHEMA negocio TO abd_dev, abd_operator;

-- ============================================================
-- 2.A. Si la BD actual es abd_prod (Producción)
--      Queremos:
--        - abd_dev: permisos amplios para desarrollo/pruebas.
--        - abd_operator: SOLO LECTURA (SELECT) en las tablas de negocio.
-- ============================================================

-- Otorgar privilegios a abd_dev (desarrollo)
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA negocio
TO abd_dev;

-- Cualquier tabla futura creada en negocio: mismo patrón para abd_dev
ALTER DEFAULT PRIVILEGES IN SCHEMA negocio
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO abd_dev;

-- Otorgar privilegios a abd_operator (solo lectura en PROD)
GRANT SELECT
ON ALL TABLES IN SCHEMA negocio
TO abd_operator;

ALTER DEFAULT PRIVILEGES IN SCHEMA negocio
GRANT SELECT ON TABLES TO abd_operator;

-- ============================================================
-- 2.B. Si la BD actual es abd_qa (QA)
--      Queremos que abd_operator pueda:
--        - TRUNCATE (modo full)
--        - SELECT, INSERT, UPDATE, DELETE en tablas de negocio
--        - Leer/escribir en tablas de auditoría
--      Para simplificar, damos ALL PRIVILEGES a abd_operator en QA.
-- ============================================================

-- Otorgar privilegios amplios a abd_operator en QA
GRANT ALL PRIVILEGES
ON ALL TABLES IN SCHEMA negocio
TO abd_operator;

ALTER DEFAULT PRIVILEGES IN SCHEMA negocio
GRANT ALL PRIVILEGES ON TABLES TO abd_operator;

-- Mantener también privilegios altos para abd_dev en QA
GRANT ALL PRIVILEGES
ON ALL TABLES IN SCHEMA negocio
TO abd_dev;

ALTER DEFAULT PRIVILEGES IN SCHEMA negocio
GRANT ALL PRIVILEGES ON TABLES TO abd_dev;
