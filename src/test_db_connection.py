# src/test_db_connection.py
# Pequeño script para probar conexiones a abd_prod y abd_qa

from config_loader import cargar_configuracion
from db_utils import obtener_conexiones_origen_destino

def main():
    cfg = cargar_configuracion()
    print("Configuración cargada OK.")
    print("Origen:", cfg.get("conexion_origen"))
    print("Destino:", cfg.get("conexion_destino"))

    conn_origen, conn_destino, _ = obtener_conexiones_origen_destino()
    print("Conexión a abd_prod OK.")
    print("Conexión a abd_qa OK.")

    conn_origen.close()
    conn_destino.close()
    print("Conexiones cerradas.")

if __name__ == "__main__":
    main()
