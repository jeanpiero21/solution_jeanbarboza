"""Paso 4. Abre el monitor en el navegador.

    python app/servidor.py

La página pregunta a este servidor varias veces por segundo, y el servidor consulta data/monitor.db.
Solo se puede abrir desde esta computadora.
"""
import csv
import io
import json
import os
import sqlite3
import webbrowser
from contextlib import contextmanager
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import crear_base
import detector
from crear_base import BASE
from simulador import FIN, INICIO, Simulador, conectar

WEB = Path(__file__).resolve().parent / "web"
ESTADOS = ("pendiente", "revisado")
VELOCIDADES = (1, 6, 12, 24, 48)     # horas simuladas por segundo
CAMIONES = ("CA01", "CA03", "CA04", "CA13", "CA23", "CA24")
simulador = Simulador()


@contextmanager
def foto():
    """Una lectura coherente: mientras dura, se ve la base tal como estaba al empezar, aunque sigan entrando datos."""
    con = conectar()
    con.row_factory = sqlite3.Row
    try:
        con.execute("BEGIN")
        yield lambda sql, parametros=(): [dict(fila) for fila in con.execute(sql, parametros)]
    finally:
        con.close()


def leer_avisos(consultar):
    avisos = consultar("SELECT * FROM avisos ORDER BY detectado, id")
    for aviso in avisos:
        aviso["detalle"] = json.loads(aviso["detalle"])
    return avisos


def leer_estado(desde_id):
    """Todo lo que la página necesita en cada consulta. De las horas, solo las que aún no tiene."""
    vuelta, corriendo = simulador.vuelta, simulador.corriendo
    with foto() as consultar:
        reloj = consultar("SELECT ahora, lecturas FROM reloj")[0]
        return dict(
            vuelta=vuelta, corriendo=corriendo, inicio=str(INICIO), fin=str(FIN), camiones=CAMIONES,
            ahora=reloj["ahora"], lecturas=reloj["lecturas"],
            viajes=consultar("SELECT COUNT(*) AS n FROM viajes")[0]["n"],
            ultimas=[fila for camion in CAMIONES for fila in consultar(
                "SELECT * FROM lecturas WHERE camion = ? ORDER BY fecha_hora DESC LIMIT 1", (camion,))],
            avisos=leer_avisos(consultar),
            horas=consultar("SELECT id, camion, hora, velocidad, caudal, contador, calculado FROM horas "
                            "WHERE id > ? ORDER BY id", (desde_id,)))


def viajes_del_aviso(id_aviso):
    """Los viajes de esa pala alrededor del aviso, para comparar los raros con los normales."""
    with foto() as consultar:
        avisos = [a for a in leer_avisos(consultar) if a["id"] == id_aviso and a["tipo"] == "peso"]
        if not avisos:
            return []
        aviso = avisos[0]
        return consultar(
            """SELECT ciclo_id, camion, descarga, sale_cargado, toneladas, toneladas_reales,
                      (descarga = ? AND toneladas - toneladas_reales >= ?) AS en_aviso
               FROM viajes
               WHERE pala = ? AND toneladas IS NOT NULL AND toneladas_reales IS NOT NULL
                 AND sale_cargado BETWEEN datetime(?, '-6 hours') AND datetime(?, '+6 hours')
               ORDER BY sale_cargado""",
            (aviso["destino"], detector.TONELADAS_DE_MAS, aviso["equipo"], aviso["inicio"], aviso["fin"]))


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"    # en Windows dejaría abrir dos servidores en el mismo puerto


class Monitor(SimpleHTTPRequestHandler):
    # En Windows, el tipo de estos archivos puede venir mal configurado.
    extensions_map = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", "": "application/octet-stream"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def responder(self, contenido, tipo="application/json; charset=utf-8", codigo=200, extra=()):
        cuerpo = contenido if isinstance(contenido, bytes) else json.dumps(contenido, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        for nombre, valor in extra:
            self.send_header(nombre, valor)
        self.end_headers()
        self.wfile.write(cuerpo)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/estado":
            desde = parse_qs(url.query).get("desde", ["0"])[0]
            return self.responder(leer_estado(int(desde) if desde.isdigit() else 0))
        if url.path == "/api/viajes":
            numero = parse_qs(url.query).get("aviso", [""])[0]
            return self.responder(viajes_del_aviso(int(numero)) if numero.isdigit() else [])
        if url.path == "/api/avisos.csv":
            return self.enviar_csv()
        if url.path.startswith("/api/"):
            return self.responder({"error": "No existe"}, codigo=404)
        return super().do_GET()

    def enviar_csv(self):
        columnas = ["detectado", "tipo", "equipo", "inicio", "fin", "mensaje", "accion", "estado", "nota", "revisado_en"]
        salida = io.StringIO()
        escritor = csv.DictWriter(salida, columnas, extrasaction="ignore")
        escritor.writeheader()
        with foto() as consultar:
            escritor.writerows(leer_avisos(consultar))
        self.responder(salida.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8",
                       extra=[("Content-Disposition", 'attachment; filename="registro_avisos.csv"')])

    def do_POST(self):
        propio = f"http://{self.headers.get('Host')}"
        acciones = {"/api/avisos": self.revisar_aviso, "/api/control": self.controlar}
        if self.path not in acciones or self.headers.get("Origin", propio) != propio:
            return self.responder({"error": "No permitido"}, codigo=403)
        try:
            datos = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)))
            respuesta = acciones[self.path](datos)
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.responder({"error": "Datos no válidos"}, codigo=400)
        self.responder(respuesta)

    def revisar_aviso(self, datos):
        """{"id": 1, "estado": "revisado", "nota": "..."}"""
        id_aviso, estado, nota = int(datos["id"]), datos["estado"], str(datos.get("nota", ""))[:300]
        if estado not in ESTADOS:
            raise ValueError(estado)
        cuando = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if estado == "revisado" else None
        con = conectar()
        con.execute("UPDATE avisos SET estado=?, nota=?, revisado_en=? WHERE id=?", (estado, nota, cuando, id_aviso))
        con.commit()
        con.close()
        return {"listo": True}

    def controlar(self, datos):
        """{"corriendo": true, "velocidad": 12, "pausar_en_aviso": false} o {"pedido": "reiniciar"}"""
        if datos.get("velocidad") in VELOCIDADES:
            simulador.horas_por_segundo = datos["velocidad"]
        if "pausar_en_aviso" in datos:
            simulador.pausar_en_aviso = bool(datos["pausar_en_aviso"])
        if "corriendo" in datos:
            simulador.corriendo = bool(datos["corriendo"])
        if datos.get("pedido") in ("reiniciar", "completar"):
            simulador.pedido = datos["pedido"]
        return {"listo": True}

    def log_message(self, *args):
        pass    # no llenar la terminal con cada pedido


def preparar():
    if not BASE.exists():
        crear_base.crear()
    simulador.start()
    simulador.listo.wait()


def abrir(puerto=8000):
    for intento in range(puerto, puerto + 10):
        try:
            return Servidor(("127.0.0.1", intento), Monitor)
        except OSError:
            continue
    raise SystemExit("No hay un puerto libre entre 8000 y 8009.")


if __name__ == "__main__":
    preparar()
    servidor = abrir()
    direccion = f"http://127.0.0.1:{servidor.server_port}"
    print(f"Monitor abierto en {direccion}  (Ctrl+C para cerrar)")
    webbrowser.open(direccion)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("Monitor cerrado.")
