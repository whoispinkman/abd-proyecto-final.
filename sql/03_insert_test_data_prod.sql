-- ============================================
-- Script: 03_insert_test_data_prod.sql
-- Descripción:
--   Inserta datos de prueba en las tablas de
--   negocio (cliente, pedido, detalle_pedido)
--   de la base de datos abd_prod.
--
-- IMPORTANTE:
--   - Este script debe ejecutarse SOLAMENTE
--     en la base de datos abd_prod.
--   - Asume que las tablas están vacías.
-- ============================================

-- Usar el esquema negocio por defecto
SET search_path TO negocio, public;

-- ============================================
-- 1. CLIENTES
-- ============================================

INSERT INTO cliente (
    id_cliente,
    nombre,
    apellido_paterno,
    apellido_materno,
    correo_electronico,
    telefono,
    direccion,
    fecha_nacimiento
) VALUES
    (1, 'Ana',    'Garcia',   'Lopez',  'ana.garcia@example.com',    '5512345678',    'Av Reforma 123, Ciudad de Mexico',                  '1995-03-12'),
    (2, 'Carlos', 'Martinez', 'Ruiz',   'carlos.martinez@example.com','5522334455',   'Av Insurgentes 450, Ciudad de Mexico',             '1988-07-22'),
    (3, 'Elena',  'Rodriguez','Perez',  'elena.rodriguez@example.com','5533445566',   'Calle Morelos 89, Naucalpan, Estado de Mexico',    '1992-11-05'),
    (4, 'Luis',   'Hernandez','Soto',   'luis.hernandez@example.com','5544556677',    'Av Universidad 3000, Ciudad de Mexico',            '1990-01-18'),
    (5, 'Maria',  'Lopez',    'Diaz',   'maria.lopez@example.com',   '5555667788',    'Calle Juarez 15, Toluca, Estado de Mexico',        '1998-09-30'),
    (6, 'Jorge',  'Ramirez',  'Ortega', 'jorge.ramirez@example.com', '5566778899',    'Calle Hidalgo 200, Guadalajara, Jalisco',          '1985-04-09');

-- Ajustar la secuencia del BIGSERIAL para que futuros INSERT
-- sin id_cliente usen un valor mayor al máximo actual.
SELECT setval('negocio.cliente_id_cliente_seq', (SELECT MAX(id_cliente) FROM cliente));

-- ============================================
-- 2. PEDIDOS
-- ============================================
-- Nota: aquí usamos id_cliente de 1 a 6, de acuerdo a los
-- clientes insertados arriba.

INSERT INTO pedido (
    id_pedido,
    id_cliente,
    fecha_pedido,
    total,
    estado
) VALUES
    (1, 1, '2025-10-01', 1500.00, 'PAGADO'),
    (2, 1, '2025-10-15',  750.00, 'PENDIENTE'),
    (3, 2, '2025-09-20', 2300.00, 'PAGADO'),
    (4, 3, '2025-11-05',  499.00, 'PAGADO'),
    (5, 4, '2025-08-30', 3200.00, 'CANCELADO'),
    (6, 4, '2025-11-10', 1250.00, 'PAGADO'),
    (7, 5, '2025-10-25',  899.00, 'PAGADO'),
    (8, 6, '2025-09-10',  150.00, 'PENDIENTE');

SELECT setval('negocio.pedido_id_pedido_seq', (SELECT MAX(id_pedido) FROM pedido));

-- ============================================
-- 3. DETALLES DE PEDIDO
-- ============================================
-- Nos aseguramos de que la suma de subtotales por pedido
-- coincida con el campo "total" de la tabla pedido.

INSERT INTO detalle_pedido (
    id_detalle,
    id_pedido,
    producto,
    cantidad,
    precio_unitario,
    subtotal
) VALUES
    -- Pedido 1 (total 1500.00)
    (1, 1, 'Laptop basica',             1, 1200.00, 1200.00),
    (2, 1, 'Mouse inalambrico',         1,  300.00,  300.00),

    -- Pedido 2 (total 750.00)
    (3, 2, 'Teclado mecanico',          1,  750.00,  750.00),

    -- Pedido 3 (total 2300.00)
    (4, 3, 'Monitor 24 pulgadas',       1, 1800.00, 1800.00),
    (5, 3, 'Cable HDMI',                1,  200.00,  200.00),
    (6, 3, 'Soporte para monitor',      1,  300.00,  300.00),

    -- Pedido 4 (total 499.00)
    (7, 4, 'Audifonos inalambricos',    1,  499.00,  499.00),

    -- Pedido 5 (total 3200.00)
    (8, 5, 'Impresora multifuncion',    1, 2500.00, 2500.00),
    (9, 5, 'Paquete de hojas A4',       2,  350.00,  700.00),

    -- Pedido 6 (total 1250.00)
    (10, 6, 'Silla ergonomica',         1, 1250.00, 1250.00),

    -- Pedido 7 (total 899.00)
    (11, 7, 'Disco duro externo 1TB',   1,  899.00,  899.00),

    -- Pedido 8 (total 150.00)
    (12, 8, 'Memoria USB 32GB',         1,  150.00,  150.00);

SELECT setval('negocio.detalle_pedido_id_detalle_seq', (SELECT MAX(id_detalle) FROM detalle_pedido));
