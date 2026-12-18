# Monitor de datos de acarreo

Avisa cuando un dato del camión deja de ser creíble.

## Cómo abrirlo

1. Tener `data/ciclos.csv` y `data/telemetria.csv` (no están en el repositorio, son datos de la mina).
2. Instalar pandas: `pip install pandas`
3. Desde la carpeta del proyecto: `python app/servidor.py`

Se abre solo en el navegador. Para cerrar, `Ctrl+C`. La primera vez prepara los datos y tarda un poco más.

## Cómo funciona

```
data/mina.db                todo lo que pasó en el mes
    |
simulador.py                hace de camiones: envía las lecturas a medida que pasa el tiempo
    v
data/monitor.db             empieza vacía y se va llenando
    |
detector.py                 cada hora simulada revisa lo nuevo y escribe los avisos
    v
servidor.py  <--  web/      la página consulta la base varias veces por segundo
```

Para usarlo con una mina en vivo habría que reemplazar `simulador.py` por la entrada real de datos.

## Las tres reglas

| Aviso | Cuándo salta |
|---|---|
| Caudal en cero | En una hora, el camión se mueve y más del 90 % de sus lecturas marca 0 |
| Combustible no cuadra | En una hora, el contador y el caudal difieren más de 50 % |
| Peso no coincide | 3 viajes del mismo turno, pala y destino registran al menos 20 t más de lo medido |

Los límites están al inicio de `detector.py`. Para probar otros: cámbialos, ejecuta `python app/detector.py`
y mira cuántos avisos salen. En el monitor, usa "Vaciar la base" para empezar de nuevo con ellos.

## Límites

- Es una simulación con un mes ya guardado, no una conexión en vivo con la mina.
- Los límites de las reglas se eligieron mirando estos mismos datos. Con otro mes u otros camiones hay que volver a comprobarlos.
- No carga los nombres de los operadores: vigila equipos, no personas.
