# Proyecto Final – Administración de Base de Datos (ABD)

## 0. Contexto y objetivo

Este proyecto implementa un **pipeline ETL completo** entre dos bases PostgreSQL:

- Origen: `abd_prod` (Producción).
- Destino: `abd_qa` (QA).

El propósito es:

- Extraer datos de negocio (clientes y pedidos).
- **Enmascarar/anonimizar** información sensible (PII) de clientes.
- Cargar los datos en un entorno de QA manteniendo:
  - **Integridad referencial**.
  - **Cargas FULL e INCREMENTALES**.
  - **Auditoría y logs**.
  - **Manejo de errores y reintentos**.
  - **Idempotencia**.
  - **Seguridad y rendimiento**.
  - **Calendarización (ejecución automática)**.

Tecnologías principales:

- **PostgreSQL 15+** (tablas en el esquema `negocio`).
- **pgAdmin 4**.
- **Python 3.10+** en Windows 10.
- Editor: **Visual Studio Code**.

---

## 1. Arquitectura general

### 1.1 Componentes

- **BD Producción (`abd_prod`)**  
  Esquema `negocio`:
  - `cliente`
  - `pedido`
  - `detalle_pedido`

- **Proceso ETL en Python (`C:\ABD_PROYECTO_FINAL`)**
  - `config/etl_config.yaml`: configuración paramétrica.
  - `.env`: credenciales de BD y salt para hash (variables de entorno).
  - `src/config_loader.py`: carga YAML + `.env`.
  - `src/db_utils.py`: manejo de conexiones a PostgreSQL.
  - `src/masking.py`: funciones de enmascaramiento.
  - `src/etl_logic.py`: lógica principal del ETL (FULL, INCREMENTAL, dry_run, auditoría, reintentos).
  - `src/etl_main.py`: punto de entrada CLI (`--modo full|incremental|dry_run`).
  - `tests/test_masking.py`: pruebas unitarias de enmascaramiento.

- **BD QA (`abd_qa`)**  
  Esquema `negocio`:
  - Tablas de negocio:
    - `cliente`
    - `pedido`
    - `detalle_pedido`
  - Tablas de auditoría:
    - `ejecucion_etl`
    - `log_detalle_etl`

- **Calendarización**
  - Tareas programadas en **Windows Task Scheduler**:
    - Ejecución incremental diaria.
    - Ejecución `dry_run` (modo prueba) opcional.

### 1.2 Diagrama de arquitectura (Mermaid)

```mermaid
flowchart LR
  subgraph PROD["PostgreSQL - abd_prod (Producción)"]
    PCLI[(negocio.cliente)]
    PPED[(negocio.pedido)]
    PDETP[(negocio.detalle_pedido)]
  end

  subgraph ETL["Python ETL - C:\\ABD_PROYECTO_FINAL"]
    CFG[config/etl_config.yaml]
    ENV[.env\nVariables de entorno]
    MAIN[etl_main.py]
    LOGIC[etl_logic.py]
    MASK[masking.py]
    DBU[db_utils.py]
  end

  subgraph QA["PostgreSQL - abd_qa (QA)"]
    QCLI[(negocio.cliente)]
    QPED[(negocio.pedido)]
    QDET[(negocio.detalle_pedido)]
    EJE[(negocio.ejecucion_etl)]
    LOGD[(negocio.log_detalle_etl)]
  end

  SCHED[Task Scheduler]

  SCHED --> MAIN
  PROD -->|Extracción\n(psycopg2)| ETL
  ETL -->|Datos enmascarados\nUPSERT| QA
  ETL -->|Insert auditoría| QA
