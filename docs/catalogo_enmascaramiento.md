# Catálogo de Enmascaramiento / Anonimización

Este documento describe las columnas consideradas como información personal identificable (PII) en el sistema y las técnicas de enmascaramiento que se aplicarán al migrar datos desde la base de datos de Producción (`abd_prod`) hacia la base de datos de QA (`abd_qa`).

## Tablas y columnas sensibles

| Tabla.Columna                       | Tipo            | ¿PII? | Técnica de enmascaramiento en QA                              | Detalle |
|------------------------------------|-----------------|-------|----------------------------------------------------------------|--------|
| `cliente.nombre`                   | VARCHAR(100)    | Sí    | Sustitución sintética                                          | Se generan nombres ficticios pero coherentes, sin relación con la persona real. |
| `cliente.apellido_paterno`         | VARCHAR(100)    | Sí    | Sustitución sintética                                          | Se generan apellidos ficticios a partir de un catálogo de apellidos comunes. |
| `cliente.apellido_materno`         | VARCHAR(100)    | Sí    | Sustitución sintética                                          | Igual que el apellido paterno; puede quedar NULL si ya era NULL en origen. |
| `cliente.correo_electronico`       | VARCHAR(200)    | Sí    | Pseudonimización determinista (hash + salt)                    | Se aplica un hash con sal fija y se construye un correo tipo `usr_<hash>@masked.local`. El mismo correo de origen siempre produce el mismo valor en QA. |
| `cliente.telefono`                 | VARCHAR(20)     | Sí    | Formato-preservado                                             | Se conservan longitud y formato (guiones, paréntesis), pero los dígitos se sustituyen por otros no relacionados con el número real. |
| `cliente.direccion`                | TEXT            | Sí    | Redacción / sustitución por texto genérico                     | Se reemplaza por texto genérico como `DIRECCION_ENMASCARADA` o por direcciones ficticias sin relación con la real. |
| `cliente.fecha_nacimiento`         | DATE            | Sí    | Generalización (ej. conservar solo año)                        | Se puede transformar a una fecha que conserve solo el año aproximado (ej. `YYYY-01-01`) o a un rango de fechas no exacto. |

## Justificación general

- **Producción (`abd_prod`)**:
  - Contiene datos que simulan ser reales. Se permite PII porque es el entorno “productivo” de referencia.
- **QA (`abd_qa`)**:
  - No debe contener PII legible.
  - Solo se preservan las claves técnicas (`id_cliente`, `id_pedido`, `id_detalle`) y los datos transaccionales (montos, fechas de pedido, productos, etc.).
  - Los datos personales se enmascaran con técnicas que:
    - No permitan volver al valor original.
    - Sean deterministas cuando es necesario (ej. correos) para mantener cierta capacidad de análisis sin filtrar PII.

## Técnicas utilizadas (resumen)

1. **Pseudonimización determinista (hash + salt)**:  
   - Se usa para `correo_electronico`.  
   - Mismo valor origen → mismo valor enmascarado.  
   - Facilita detectar duplicados sin conocer el correo real.

2. **Formato-preservado**:  
   - Se usa para `telefono`.  
   - Mantiene estructura de número telefónico, pero cambia todos los dígitos.

3. **Sustitución sintética**:  
   - Se usa para nombres y apellidos.  
   - Se generan valores ficticios a partir de catálogos de nombres y apellidos.

4. **Redacción / generalización**:  
   - Se usa para `direccion` y `fecha_nacimiento`.  
   - Se reemplaza por texto genérico o fechas “aproximadas” que no expongan la fecha real.
