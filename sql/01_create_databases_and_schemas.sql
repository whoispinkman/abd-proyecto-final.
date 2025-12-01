
-- ============================================
-- 1. CREACIÓN DE BASES DE DATOS
-- ============================================

-- Base de datos de Producción
CREATE DATABASE abd_prod
  WITH 
    ENCODING = 'UTF8'
    LC_COLLATE = 'C'
    LC_CTYPE   = 'C'
    TEMPLATE   = template0;

-- Base de datos de QA (enmascarada)
CREATE DATABASE abd_qa
  WITH 
    ENCODING = 'UTF8'
    LC_COLLATE = 'C'
    LC_CTYPE   = 'C'
    TEMPLATE   = template0;


-- ============================================
-- 2. CREACIÓN DE ESQUEMAS "negocio"
-- ============================================

-- En abd_prod:

CREATE SCHEMA negocio;

-- En abd_qa:

CREATE SCHEMA negocio;
