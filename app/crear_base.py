"""Paso 1. Pasa los dos CSV a una base de datos SQLite: data/mina.db.

Esta base es "la mina": guarda todo lo que pasó en el mes. El monitor no la mira directamente,
solo recibe de ella lo que el simulador le va enviando.

Se ejecuta solo la primera vez que se abre el monitor, o a mano con:
    python app/crear_base.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

DATOS = Path(__file__).resolve().parent.parent / "data"
BASE = DATOS / "mina.db"

HORAS_VIAJE = ["llega_carguio", "sale_cargado", "llega_descarga", "sale_vacio", "fin"]

# El nombre del operador NO se carga: el monitor vigila equipos, no personas.
COLUMNAS_VIAJE = ["ciclo_id", "camion", "turno", "pala", "carguio", "descarga",
                  "toneladas", "toneladas_reales"] + HORAS_VIAJE
COLUMNAS_LECTURA = ["camion", "fecha_hora", "velocidad", "caudal", "combustible"]


def leer_csv(nombre, columnas):
    """PowerShell guarda los CSV en UTF-16 y CMD en UTF-8. Los dos primeros bytes lo delatan."""
    ruta = DATOS / nombre
    with open(ruta, "rb") as archivo:
        codificacion = "utf-16" if archivo.read(2) == b"\xff\xfe" else "utf-8"
    return pd.read_csv(ruta, encoding=codificacion, usecols=columnas)[columnas]


def a_fecha(columna):
    """Las horas vienen con y sin milisegundos: ISO8601 acepta ambas."""
    return pd.to_datetime(columna, format="ISO8601")


def como_texto(columna):
    """SQLite no tiene tipo fecha: se guarda como texto AAAA-MM-DD HH:MM:SS.mmm, que ordena bien."""
    return columna.dt.strftime("%Y-%m-%d %H:%M:%S.%f").str[:-3]


def crear():
    print("Leyendo los CSV...")
    viajes = leer_csv("ciclos.csv", COLUMNAS_VIAJE)
    lecturas = leer_csv("telemetria.csv", COLUMNAS_LECTURA)

    # El mismo camión se llama CA01 en ciclos y CA-01 en telemetria.
    lecturas["camion"] = lecturas["camion"].str.replace("-", "", regex=False)

    for hora in HORAS_VIAJE:
        viajes[hora] = como_texto(a_fecha(viajes[hora]))
    lecturas["fecha_hora"] = como_texto(a_fecha(lecturas["fecha_hora"]))
    lecturas = lecturas.sort_values(["camion", "fecha_hora"])

    print(f"Guardando {len(viajes):,} viajes y {len(lecturas):,} lecturas...")
    temporal = BASE.with_suffix(".tmp")
    temporal.unlink(missing_ok=True)
    con = sqlite3.connect(temporal)
    viajes.to_sql("viajes", con, index=False)
    lecturas.to_sql("lecturas", con, index=False, chunksize=100_000)
    con.execute("CREATE INDEX ix_viajes ON viajes (pala, sale_cargado)")
    con.execute("CREATE INDEX ix_lecturas ON lecturas (camion, fecha_hora)")
    con.commit()
    con.close()
    temporal.replace(BASE)   # solo aparece mina.db si todo salió bien
    print("Base creada:", BASE)


if __name__ == "__main__":
    crear()
