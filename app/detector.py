"""Paso 3. Revisa lo que hay en la base del monitor y escribe los avisos.

Tres reglas, una por cada hallazgo:

  1. caudal_cero   El camión se mueve, pero el caudal marca cero.
  2. combustible   El contador de combustible y el caudal no cuentan lo mismo.
  3. peso          El peso registrado no coincide con el peso medido.

Mientras corre la simulación se ejecuta solo, cada hora simulada.
Para probar otros límites con el mes completo, sin abrir el monitor:
    python app/detector.py
"""
import json
import sqlite3
from statistics import median

import pandas as pd

from crear_base import BASE

# ---- Límites de cada regla: se cambian aquí ---------------------------------
VELOCIDAD_MINIMA = 5        # por encima de esto, el camión se está moviendo
LECTURAS_MINIMAS = 10       # lecturas en movimiento para poder juzgar una hora
PARTE_EN_CERO = 0.90        # si más del 90 % marca cero, el medidor no está midiendo

HUECO_MAXIMO_S = 180        # con más de 3 min sin datos, ese tramo no se compara
MINUTOS_MINIMOS = 30        # minutos con datos para poder juzgar una hora
CONSUMO_MINIMO = 10         # con menos consumo, la comparación no dice nada
DIFERENCIA_MAXIMA = 0.50    # contador y caudal pueden diferir hasta 50 %

TONELADAS_DE_MAS = 20       # registrado menos medido
VIAJES_MINIMOS = 3          # viajes así, mismo turno, pala y destino
CAMBIO_DE_TURNO = pd.Timedelta("6h50min")
# -----------------------------------------------------------------------------


def resumir_por_hora(t):
    """Una fila por camión y hora, con todo lo que necesitan las reglas 1 y 2."""
    t = t.sort_values(["camion", "fecha_hora"])
    t["fecha_hora"] = pd.to_datetime(t["fecha_hora"], format="ISO8601")
    t["hora"] = t["fecha_hora"].dt.floor("h")

    # Regla 1: en movimiento, cuántas lecturas marcan cero.
    t["mov"] = (t["velocidad"] > VELOCIDAD_MINIMA) & t["caudal"].notna()
    t["cero"] = t["mov"] & (t["caudal"] == 0)
    t["vel_mov"] = t["velocidad"].where(t["mov"])

    # Regla 2: lo que avanzó el contador contra caudal x tiempo, entre lecturas seguidas.
    siguiente = t.groupby("camion")[["fecha_hora", "combustible"]].shift(-1)
    segundos = (siguiente["fecha_hora"] - t["fecha_hora"]).dt.total_seconds()
    sube = siguiente["combustible"] - t["combustible"]
    util = (segundos < HUECO_MAXIMO_S) & sube.notna() & t["caudal"].notna()
    t["segundos"] = segundos.where(util)
    t["contador"] = sube.where(util)
    t["calculado"] = (t["caudal"] * segundos / 3600).where(util)

    horas = t.groupby(["camion", "hora"]).agg(
        velocidad=("velocidad", "mean"), caudal=("caudal", "mean"),
        vel_mov=("vel_mov", "mean"), mov=("mov", "sum"), cero=("cero", "sum"),
        segundos=("segundos", "sum"), contador=("contador", "sum"),
        calculado=("calculado", "sum")).reset_index()
    return horas


def juntar(horas, falla):
    """Une las horas seguidas con falla en un solo episodio. Se cierra con la primera hora buena."""
    episodios, abierto = [], []
    for fila, mala in zip(horas.itertuples(), falla):
        if mala:
            abierto.append(fila)
        elif abierto:
            episodios.append((abierto, fila.hora))
            abierto = []
    if abierto:
        episodios.append((abierto, None))     # sigue abierto al terminar los datos
    return episodios


def regla_caudal_cero(horas):
    for camion, h in horas[horas["mov"] >= LECTURAS_MINIMAS].groupby("camion"):
        for filas, fin in juntar(h, h["cero"] / h["mov"] > PARTE_EN_CERO):
            frase = lambda fs: (f"{camion} se mueve (velocidad media {sum(f.vel_mov for f in fs) / len(fs):.0f}) "
                                "y el caudal marca 0.")
            yield dict(
                tipo="caudal_cero", equipo=camion, inicio=filas[0].hora, fin=fin,
                detectado=filas[0].hora + pd.Timedelta(hours=1),
                mensaje=frase(filas),
                accion="Revisar el medidor de caudal de este camión y su conexión.",
                detalle=dict(horas=len(filas)))


def describir_combustible(camion, filas):
    veces = [f.contador / f.calculado for f in filas]
    saltos = [f.contador for f, r in zip(filas, veces) if r < 0 or r > 20]
    quietas = sum(0 <= r < 0.05 for r in veces)
    otras = [r for r in veces if 0.05 <= r <= 20]
    partes = []
    if otras:
        partes.append(f"en {len(otras)} h el contador avanza {median(otras):.1f} veces lo que dice el caudal")
    if quietas:
        partes.append(f"en {quietas} h el contador no avanza, aunque hay caudal")
    if saltos:
        partes.append(f"el contador salta de golpe ({max(saltos, key=abs):+,.0f} en una hora)")
    return f"{camion}: " + "; ".join(partes) + "."


def regla_combustible(horas):
    juzgables = horas[(horas["segundos"] >= MINUTOS_MINIMOS * 60) & (horas["calculado"] >= CONSUMO_MINIMO)]
    for camion, h in juzgables.groupby("camion"):
        for filas, fin in juntar(h, (h["contador"] / h["calculado"] - 1).abs() > DIFERENCIA_MAXIMA):
            yield dict(
                tipo="combustible", equipo=camion, inicio=filas[0].hora, fin=fin,
                detectado=filas[0].hora + pd.Timedelta(hours=1),
                mensaje=describir_combustible(camion, filas),
                accion="Revisar escala y unidades del medidor. No usar el consumo de estas horas.",
                detalle=dict(horas=len(filas)))


def regla_peso(v):
    v = v.dropna(subset=["toneladas", "toneladas_reales"]).copy()
    v["sale_cargado"] = pd.to_datetime(v["sale_cargado"], format="ISO8601")
    v["guardia"] = (v["sale_cargado"] - CAMBIO_DE_TURNO).dt.date.astype(str) + " " + v["turno"]
    raros = v[v["toneladas"] - v["toneladas_reales"] >= TONELADAS_DE_MAS].sort_values("sale_cargado")
    for (guardia, pala, destino), g in raros.groupby(["guardia", "pala", "descarga"]):
        if len(g) < VIAJES_MINIMOS:
            continue
        frase = lambda v: (f"{len(v)} viajes de {pala} a {destino}: registrado {v['toneladas'].median():.0f} t, "
                           f"medido {v['toneladas_reales'].median():.0f} t.")
        yield dict(
            tipo="peso", equipo=pala, inicio=g["sale_cargado"].iloc[0], fin=g["sale_cargado"].iloc[-1],
            detectado=g["sale_cargado"].iloc[VIAJES_MINIMOS - 1],
            mensaje=frase(g),
            accion="Confirmar con despacho si la carga baja es intencional.",
            detalle=dict(viajes=len(g), destino=destino, guardia=guardia))


def aplicar_reglas(horas, viajes):
    avisos = [*regla_caudal_cero(horas), *regla_combustible(horas), *regla_peso(viajes)]
    return sorted(avisos, key=lambda a: a["detectado"])


def texto(fecha):
    return None if fecha is None else fecha.strftime("%Y-%m-%d %H:%M:%S")


def actualizar_avisos(con):
    """Aplica las reglas a lo que ya llegó. Un aviso que sigue abierto se actualiza, no se repite."""
    horas = pd.read_sql("SELECT * FROM horas ORDER BY camion, hora", con)
    horas["hora"] = pd.to_datetime(horas["hora"])
    nuevos = 0
    for a in aplicar_reglas(horas, pd.read_sql("SELECT * FROM viajes", con)):
        clave = (a["tipo"], a["equipo"], texto(a["inicio"]), a["detalle"].get("destino", ""))
        datos = (texto(a["fin"]), a["mensaje"], json.dumps(a["detalle"], ensure_ascii=False))
        cambio = con.execute("UPDATE avisos SET fin=?, mensaje=?, detalle=? "
                             "WHERE tipo=? AND equipo=? AND inicio=? AND destino=?", (*datos, *clave))
        if cambio.rowcount == 0:
            con.execute("INSERT INTO avisos (fin, mensaje, detalle, tipo, equipo, inicio, destino, detectado, accion) "
                        "VALUES (?,?,?,?,?,?,?,?,?)", (*datos, *clave, texto(a["detectado"]), a["accion"]))
            nuevos += 1
    return nuevos


def probar_mes_completo():
    con = sqlite3.connect(BASE)
    print("Revisando el mes completo...")
    horas = resumir_por_hora(pd.read_sql("SELECT * FROM lecturas", con))
    avisos = aplicar_reglas(horas, pd.read_sql("SELECT * FROM viajes", con))
    con.close()
    print(f"{len(avisos)} avisos:")
    for tipo in ("caudal_cero", "combustible", "peso"):
        equipos = sorted({a["equipo"] for a in avisos if a["tipo"] == tipo})
        print(f"  {tipo:12} {sum(a['tipo'] == tipo for a in avisos):3}  {', '.join(equipos)}")
    return avisos


if __name__ == "__main__":
    probar_mes_completo()
