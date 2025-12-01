# src/etl_main.py
# ------------------------------------------------------------
# Punto de entrada CLI del ETL.
# Permite ejecutar el proceso en modo:
#   - full
#   - incremental
#   - dry_run
# Y además permite sobreescribir el batch_size por línea de comandos.
# ------------------------------------------------------------

import argparse

from etl_logic import ejecutar_etl


def main():
    parser = argparse.ArgumentParser(
        description="ETL Proyecto Final ABD - PostgreSQL (abd_prod -> abd_qa)"
    )

    parser.add_argument(
        "--modo",
        choices=["full", "incremental", "dry_run"],
        help="Modo de ejecución del ETL (si se omite, usa el modo por defecto del YAML).",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        help="Tamaño del lote (batch) para inserciones. Si se omite, se usa el valor definido en etl_config.yaml.",
    )

    args = parser.parse_args()

    ejecutar_etl(
        modo=args.modo,
        batch_size_override=args.batch_size,
    )


if __name__ == "__main__":
    main()
