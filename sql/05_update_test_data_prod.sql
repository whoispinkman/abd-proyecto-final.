-- ============================================================
-- Script: 05_update_test_data_prod.sql
-- Descripción:
--   Simula cambios en la base abd_prod para probar
--   la carga incremental del ETL.
--   - Actualiza datos de un cliente
--   - Inserta un nuevo pedido y su detalle
-- ============================================================

SET search_path TO negocio, public;

-- 1) Actualizar datos de un cliente existente (id_cliente = 1)
--    Cambiamos nombre, teléfono y fecha_actualizacion.

UPDATE cliente
   SET nombre = 'Ana Actualizada',
       telefono = '5599990000',
       fecha_actualizacion = NOW()
 WHERE id_cliente = 1;

-- 2) Insertar un nuevo pedido para el cliente 1
--    (con fecha_actualizacion = NOW()).

INSERT INTO pedido (
    id_cliente,
    fecha_pedido,
    total,
    estado,
    fecha_creacion,
    fecha_actualizacion
) VALUES (
    1,
    CURRENT_DATE,
    1999.00,
    'PAGADO',
    NOW(),
    NOW()
);

-- Tomamos el id_pedido recién generado
-- (Esto es específico de esta sesión de prueba).
-- En pgAdmin puedes ver el último id con:
--   SELECT MAX(id_pedido) FROM pedido;
-- pero aquí vamos a asumir que es el mayor id_pedido actual.

-- 3) Insertar detalle para el nuevo pedido (último id_pedido)
DO $$
DECLARE
    v_id_pedido BIGINT;
BEGIN
    SELECT MAX(id_pedido)
      INTO v_id_pedido
      FROM pedido;

    INSERT INTO detalle_pedido (
        id_pedido,
        producto,
        cantidad,
        precio_unitario,
        subtotal,
        fecha_creacion,
        fecha_actualizacion
    ) VALUES (
        v_id_pedido,
        'Teclado gamer RGB',
        1,
        1999.00,
        1999.00,
        NOW(),
        NOW()
    );
END;
$$;
