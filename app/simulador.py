"""Paso 2. Hace de "camiones": envía las lecturas a la base del monitor a medida que pasa el tiempo.

    data/mina.db      todo lo que pasó en el mes
    data/monitor.db   empieza vacía y se va llenando

Para usar el monitor con una mina en vivo, solo habría que reemplazar este archivo
por uno que reciba las lecturas reales. El detector y la página no cambiarían.
"""
import sqlite3
import threading
import time

import pandas as pd

import detector
from crear_base import BASE, DATOS

MONITOR = DATOS / "monitor.db"
INICIO = pd.Timestamp("2026-08-15")
FIN = pd.Timestamp("2026-09-15")
HORA = pd.Timedelta("1h")
COLUMNAS_HORA = ["camion", "hora", "velocidad", "caudal", "vel_mov", "mov", "cero", "segundos", "contador", "calculado"]

TABLAS = """
CREATE TABLE IF NOT EXISTS lecturas (camion TEXT, fecha_hora TEXT, velocidad REAL, caudal REAL, combustible REAL);
CREATE INDEX IF NOT EXISTS ix_lecturas ON lecturas (camion, fecha_hora);
CREATE TABLE IF NOT EXISTS viajes (ciclo_id INTEGER, camion TEXT, turno TEXT, pala TEXT, descarga TEXT,
    sale_cargado TEXT, toneladas REAL, toneladas_reales REAL);
CREATE TABLE IF NOT EXISTS horas (id INTEGER PRIMARY KEY, camion TEXT, hora TEXT, velocidad REAL, caudal REAL,
    vel_mov REAL, mov INTEGER, cero INTEGER, segundos REAL, contador REAL, calculado REAL);
CREATE TABLE IF NOT EXISTS avisos (id INTEGER PRIMARY KEY, tipo TEXT, equipo TEXT, destino TEXT, inicio TEXT, fin TEXT,
    detectado TEXT, mensaje TEXT, accion TEXT, detalle TEXT, estado TEXT DEFAULT 'pendiente', nota TEXT DEFAULT '',
    revisado_en TEXT);
CREATE TABLE IF NOT EXISTS reloj (id INTEGER PRIMARY KEY CHECK (id = 1), ahora TEXT, hora_revisada TEXT, lecturas INTEGER);
"""


def a_texto(momento):
    return momento.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def conectar():
    con = sqlite3.connect(MONITOR, timeout=10)
    con.execute("PRAGMA journal_mode = WAL")     # la página puede leer mientras entran datos
    con.execute("PRAGMA synchronous = NORMAL")
    return con


class Simulador(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.corriendo = False
        self.horas_por_segundo = 12
        self.pausar_en_aviso = False
        self.pedido = None      # "reiniciar" o "completar"
        self.listo = threading.Event()   # avisa cuando las tablas ya existen
        self.vuelta = 1         # cambia al reiniciar, para que la página borre lo que tenía

    def run(self):
        con = conectar()
        con.execute("ATTACH DATABASE ? AS mina", (str(BASE),))
        con.executescript(TABLAS)
        self.poner_reloj_inicial(con)
        self.listo.set()
        antes = time.monotonic()
        while True:
            time.sleep(0.2)
            ahora = time.monotonic()
            pasaron, antes = min(ahora - antes, 1), ahora
            pedido, self.pedido = self.pedido, None
            if pedido == "reiniciar":
                self.vaciar(con)
            elif pedido == "completar":
                self.corriendo = False
                while self.pedido is None and self.avanzar(con, pd.Timedelta("2D"))[0] < FIN:
                    pass
            elif self.corriendo:
                momento, nuevos = self.avanzar(con, HORA * self.horas_por_segundo * pasaron)
                if momento >= FIN or (nuevos and self.pausar_en_aviso):
                    self.corriendo = False

    def poner_reloj_inicial(self, con):
        con.execute("INSERT OR IGNORE INTO reloj VALUES (1, ?, ?, 0)",
                    (a_texto(INICIO - pd.Timedelta("1ms")), a_texto(INICIO)))
        con.commit()

    def vaciar(self, con):
        self.corriendo = False
        for tabla in ("lecturas", "viajes", "horas", "avisos", "reloj"):
            con.execute(f"DELETE FROM {tabla}")
        self.vuelta += 1
        self.poner_reloj_inicial(con)

    def avanzar(self, con, cuanto):
        """Mueve el reloj, copia lo que ocurrió en ese rato y revisa las horas que ya se completaron.

        Todo se guarda junto al final (commit): si el programa se corta a la mitad, no queda un paso incompleto.
        """
        antes, revisada = con.execute("SELECT ahora, hora_revisada FROM reloj").fetchone()
        ahora = min(pd.Timestamp(antes) + cuanto, FIN)
        camiones = [f[0] for f in con.execute("SELECT DISTINCT camion FROM mina.viajes")]
        entraron = 0
        for camion in camiones:
            entraron += con.execute(
                """INSERT INTO lecturas SELECT camion, fecha_hora, velocidad, caudal, combustible FROM mina.lecturas
                   WHERE camion = ? AND fecha_hora > ? AND fecha_hora <= ?""", (camion, antes, a_texto(ahora))).rowcount
        con.execute("""INSERT INTO viajes SELECT ciclo_id, camion, turno, pala, descarga, sale_cargado, toneladas, toneladas_reales
                       FROM mina.viajes WHERE sale_cargado > ? AND sale_cargado <= ?""", (antes, a_texto(ahora)))

        # Una hora se revisa cuando ya pasó entera, más los 3 min que puede tardar la lectura siguiente.
        margen = pd.Timedelta(seconds=0 if ahora == FIN else detector.HUECO_MAXIMO_S)
        desde, hasta = pd.Timestamp(revisada), (ahora - margen).floor("h")
        nuevos = 0
        if hasta > desde:
            tramo = pd.read_sql(
                f"""SELECT * FROM lecturas WHERE camion IN ({','.join('?' * len(camiones))})
                    AND fecha_hora >= ? AND fecha_hora < ?""", con,
                params=(*camiones, a_texto(desde), a_texto(hasta + margen)))
            horas = detector.resumir_por_hora(tramo)
            horas = horas[horas["hora"] < hasta].sort_values(["hora", "camion"])
            horas["hora"] = horas["hora"].dt.strftime("%Y-%m-%d %H:%M:%S")
            horas = horas[COLUMNAS_HORA].astype(object).where(horas[COLUMNAS_HORA].notna(), None)
            con.executemany(f"INSERT INTO horas ({', '.join(COLUMNAS_HORA)}) VALUES ({','.join('?' * len(COLUMNAS_HORA))})",
                            horas.values.tolist())
            nuevos = detector.actualizar_avisos(con)
            revisada = a_texto(hasta)
        con.execute("UPDATE reloj SET ahora = ?, hora_revisada = ?, lecturas = lecturas + ?", (a_texto(ahora), revisada, entraron))
        con.commit()
        return ahora, nuevos
