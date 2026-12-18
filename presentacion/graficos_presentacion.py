"""Genera los gráficos de la presentación.

Se ejecuta desde la carpeta raíz del proyecto:
    python presentacion/graficos_presentacion.py

Crea en presentacion/:
    caudal_cero.png  CA04: el caudal cae a 0 con el camión en marcha (diapositiva de caudal)
    cuadre.png       Contador frente a caudal × tiempo en CA24, CA13 y CA23 (diapositiva de combustible)

Usa los mismos criterios que el notebook 01_eda.ipynb (secciones 4.2 y 4.4).
"""
from pathlib import Path

import matplotlib
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

matplotlib.use("Agg")

DATOS = Path("data")
SALIDA = Path("presentacion")

# Colores de la presentación
TINTA, GRIS, FONDO, COBRE, AZUL, REJILLA = "#1B2A3A", "#5A6878", "#F6F4EF", "#C8641E", "#2F6690", "#E2DED5"
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 15,
    "axes.edgecolor": REJILLA, "axes.labelcolor": GRIS,
    "xtick.color": GRIS, "ytick.color": GRIS,
    "axes.spines.top": False, "axes.spines.right": False,
    "figure.facecolor": FONDO, "axes.facecolor": FONDO, "savefig.facecolor": FONDO,
})

# Fechas en español sin depender del idioma del equipo: "27 ago", "5 sep"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
FECHA_ES = matplotlib.ticker.FuncFormatter(
    lambda x, pos: f"{mdates.num2date(x).day} {MESES[mdates.num2date(x).month - 1]}")

# Telemetría preparada igual que en el notebook
telemetria = pd.read_csv(DATOS / "telemetria.csv", encoding="utf-16",
                         usecols=["camion", "fecha_hora", "velocidad", "caudal", "combustible"])
telemetria["camion"] = telemetria["camion"].str.replace("-", "")
telemetria["fecha_hora"] = pd.to_datetime(telemetria["fecha_hora"], format="ISO8601")
telemetria = telemetria.sort_values(["camion", "fecha_hora"])


# 1. CA04: caudal y velocidad, promedio cada 6 horas con el camión en movimiento
ca04 = telemetria[telemetria["camion"] == "CA04"].set_index("fecha_hora")
prom = ca04[ca04["velocidad"] > 5][["caudal", "velocidad"]].resample("6h").mean()

fig, ax = plt.subplots(figsize=(13, 6), dpi=200)
ax.axvspan(pd.Timestamp("2026-08-27"), prom.index.max() + pd.Timedelta("6h"), color="#F1DCCB", lw=0)
ax.plot(prom.index, prom["caudal"], color=COBRE, lw=2.6, label="Caudal de combustible")
ax2 = ax.twinx()
ax2.plot(prom.index, prom["velocidad"], color=AZUL, lw=2, alpha=0.85, label="Velocidad")
ax.set_ylim(-3, 80)
ax2.set_ylim(-1.5, 40)
ax.set_ylabel("Caudal [L³/T]", color=COBRE)
ax2.set_ylabel("Velocidad [L/T]", color=AZUL)
ax2.spines["right"].set_visible(True)
ax2.spines["right"].set_color(REJILLA)
ax2.tick_params(colors=GRIS)
ax.text(pd.Timestamp("2026-08-27 12:00"), 72, "Desde el 27 de agosto: caudal en 0, camión en marcha",
        color="#8A3F0E", fontsize=15, weight="bold")
ax.grid(axis="y", color=REJILLA, lw=0.8)
ax.xaxis.set_major_formatter(FECHA_ES)
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left", ncol=1)
plt.tight_layout()
plt.savefig(SALIDA / "caudal_cero.png")
plt.close()


# 2. Cuadre: lo que subió el contador frente a caudal × tiempo, acumulado,
#    solo en tramos con datos (lecturas seguidas a menos de 3 min y con caudal) y sin saltos
fig, axs = plt.subplots(1, 3, figsize=(15, 5.6), dpi=200)
for ax, camion in zip(axs, ["CA24", "CA13", "CA23"]):
    g = telemetria[telemetria["camion"] == camion]
    horas = g["fecha_hora"].diff().shift(-1).dt.total_seconds() / 3600
    sube = g["combustible"].shift(-1) - g["combustible"]
    con_datos = (horas < 0.05) & g["caudal"].notna()
    sin_saltos = sube.abs() < 100

    caudal_tiempo = (g["caudal"] * horas).where(con_datos, 0).cumsum()
    contador = sube.where(con_datos & sin_saltos, 0).clip(lower=0).cumsum()
    print(f"{camion}: caudal × tiempo {caudal_tiempo.iloc[-1]:,.0f}  contador {contador.iloc[-1]:,.0f}")

    d = pd.DataFrame({"caudal": caudal_tiempo.values, "contador": contador.values},
                     index=g["fecha_hora"]).resample("6h").last()
    ax.plot(d.index, d["contador"], color=AZUL, lw=5, alpha=0.35, label="Contador de combustible")
    ax.plot(d.index, d["caudal"], color=COBRE, lw=2.4, label="Caudal integrado")
    ax.set_title(camion + ("  ·  cuadra" if camion == "CA24" else "  ·  no cuadra"),
                 loc="left", color=TINTA, fontsize=17, weight="bold")
    ax.xaxis.set_major_formatter(FECHA_ES)
    ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=[15, 25, 5]))
    ax.grid(axis="y", color=REJILLA, lw=0.8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, p: f"{x:,.0f}".replace(",", ".")))
axs[0].legend(frameon=False, loc="upper left")
axs[0].set_ylabel("Volumen acumulado [L³]")
plt.tight_layout()
plt.savefig(SALIDA / "cuadre.png")
plt.close()
