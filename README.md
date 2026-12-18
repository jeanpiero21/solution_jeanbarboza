# Reto técnico GUNJOP: datos de acarreo de 6 camiones

Un mes de datos (15 de agosto al 14 de septiembre de 2026) de 6 camiones de acarreo: 8.747 viajes y 2,26 millones de lecturas de telemetría.

## Resumen ejecutivo

**Presentación de los hallazgos: [infografia.pdf](infografia.pdf)** (8 diapositivas).

En un mes de datos encontré tres fallas que la operación no estaba viendo:

1. **Caudal de combustible inconsistente.** El camión CA04 sigue trabajando desde el 27 de agosto, pero su caudal marca 0: son 430 h sin medir consumo. Además, CA13 registra caudales negativos, que son imposibles.
2. **Carga baja en la pala FR01 (Botadero Ripios).** El 59 % de sus viajes pesa menos de lo registrado y el 39 % pesa menos de 200 t, cuando el resto de las palas carga unas 237 t. Equivale a unos 79 viajes de más en el mes.
3. **Contador de combustible descuadrado.** En CA13 y CA23 el contador de combustible marca 4,2 y 2 veces lo que pasó por el caudal.

Para que la operación actúe a tiempo, construí un monitor que revisa los datos cada hora y avisa cuando aparece alguna de estas fallas.

## Resultados

### Qué encontré

Encontré lecturas que no son consistentes con la operación: anomalías en el caudal de combustible, en el tonelaje cargado y en el cuadre entre los dos sensores de combustible.

| | Hallazgo | Dónde | Tamaño |
|---|---|---|---|
| 1 | El caudal marca 0 con el camión en movimiento | Camión CA04, desde el 27 de agosto | 430 h de operación sin medir consumo |
| 1 | El caudal marca valores negativos | Camión CA13 | 2.841 lecturas, mínimo −103,6 |
| 2 | Los camiones salen con menos carga de la registrada, cuando lo normal es llevar más | Pala FR01, carguío Botadero Ripios | 59 % de sus viajes pesan menos de lo registrado; el 39 % pesa menos de 200 t |
| 3 | El contador de combustible no cuadra con el caudal | Camiones CA13 y CA23 | El contador de combustible marca 4,2 y 2 veces lo que pasó por el caudal |

#### 1. Lecturas de caudal inconsistentes

![CA04: caudal y velocidad promedio cada 6 horas](presentacion/caudal_cero.png)

- **Caudal en cero con el camión en movimiento (CA04).** Hasta el 26 de agosto el caudal sube y baja con la velocidad, como en los demás camiones. Desde el 27 de agosto la velocidad sigue normal, así que el camión trabaja, pero el caudal queda en 0. Son 430 h en movimiento sin dato de consumo, y el 70 % de sus lecturas en movimiento del mes marcan 0. El contador de combustible también se congela: sube solo 3 unidades en esos 19 días.
- **Caudal negativo (CA13).** Es el único camión con caudal negativo: 2.841 lecturas, con un mínimo de −103,6. Un caudal de combustible no puede ser negativo.

**Hipótesis:** en CA04 el sensor de caudal dejó de medir. Como el contador de combustible se congela el mismo día, es probable que los dos dependan del mismo medidor. En CA13 los negativos apuntan a un sensor descalibrado.

#### 2. Anomalía en el tonelaje: FR01 carga menos de lo registrado

El peso medido (`toneladas_reales`) tiene dos cimas: una grande, entre 220 y 255 t, y una **cima corta, por debajo de 200 t**, que es la que analicé. El peso registrado (`toneladas`), en cambio, casi no varía.

![Histogramas del peso medido y del registrado](graficos/histograma_pesos.png)

La cima corta se ve aún más clara en la diferencia entre los dos pesos (medido − registrado). Lo normal es una diferencia positiva, de unas +25 t, porque el camión lleva más de lo registrado. La cima corta forma un grupo aparte, entre −115 y −15 t: viajes que pesan mucho menos de lo registrado.

![Diferencia entre peso medido y registrado, con la cima corta marcada](graficos/diferencia_pesos.png)

Al separar los viajes por pala, la cima corta es casi toda de **FR01, que carga en Botadero Ripios: 200 de sus 206 viajes (97 %)**. FR01 y Botadero Ripios son exactamente los mismos viajes.

![La cima corta del peso medido es casi toda de FR01](graficos/cima_corta.png)

![Porcentaje de viajes que pesan menos de lo registrado, por pala](graficos/registrado_mayor.png)

- Cada viaje trae dos pesos: `toneladas` (registrado) y `toneladas_reales` (medido). **Lo normal es que el camión lleve más de lo registrado:** pasa en el 95,4 % de los viajes, y en las otras 8 palas el peso medido queda unas 25 t por encima. En esas palas, un viaje que pese menos de lo registrado es raro (2,2 % o menos).
- **FR01 es la excepción: el 59 % de sus viajes (300 de 507) pesa menos de lo registrado**, en promedio 36 t por debajo. En el mes son 10.920 t menos de lo que se registró.
- **El 39 % de los viajes de FR01 pesa menos de 200 t.** Su carga promedio es de 200 t, frente a 237 t en las demás palas.
- Los dos porcentajes no se suman: los 200 viajes de menos de 200 t están dentro de los 300 que pesan menos de lo registrado. El peso registrado de FR01 casi no varía (entre 210 y 235 t), así que todo viaje de menos de 200 t queda por debajo de él.
- Ocurre durante todo el mes y en los 6 camiones: no es un evento puntual ni la falla de un camión.

**Hipótesis:** FR01 es la única pala que carga en Botadero Ripios. El ripio es un material menos denso, lo que podría explicar las cargas bajas: el camión se llena en volumen antes de llegar al peso. También puede ser la forma de cargar de esa pala: menos pasadas del balde o baldes incompletos. Con estos datos no se puede separar si la causa es la pala o el material.

#### 3. El caudal y el contador de combustible no cuadran

![Contador frente a caudal × tiempo en CA24, CA13 y CA23](presentacion/cuadre.png)

Si los dos sensores miden bien, lo que suma el contador de combustible tiene que ser igual al caudal acumulado en el tiempo (caudal × horas). Los comparé en los mismos tramos: lecturas seguidas a menos de 3 minutos y con caudal registrado.

| Camión | Horas con datos | Caudal acumulado [L³] | Subida del contador de combustible [L³] | Coeficiente contador de combustible / caudal | Saltos del contador de combustible descartados |
|---|---|---|---|---|---|
| CA01 | 590 | 19.675 | 19.386 | 0,99 | 0 |
| CA03 | 255 | 8.515 | 8.378 | 0,98 | 0 |
| CA24 | 608 | 21.683 | 21.243 | 0,98 | 2 |
| CA04 | 711 | 9.036 | 8.870 | 0,98 | 0 |
| **CA13** | 545 | 21.061 | 89.240 | **4,24** | 15 |
| **CA23** | 478 | 11.249 | 22.868 | **2,03** | 3 |

- **Unidades:** la base no trae unidades, así que uso su dimensión (L = longitud, T = tiempo): caudal [L³/T], volumen de combustible [L³] y velocidad [L/T]. Los valores están en la unidad que entrega cada sensor.
- **Coeficiente:** lo que suma el contador de combustible dividido entre el caudal acumulado. En un camión sano es cercano a 1.
- **Saltos descartados:** cambios del contador de combustible de más de 100 unidades entre dos lecturas seguidas (segundos), físicamente imposibles. CA13 llega a saltar a unos 2 millones.
- **Por qué los valores son menores que el avance total del contador de combustible:** solo cuentan las horas con datos de los dos sensores, de las 744 h del mes. Los huecos sin datos y los saltos quedan fuera, para que la comparación sea justa.

- CA01, CA03 y CA24 cuadran casi exacto, lo que valida el método.
- CA04 cuadra solo porque sus dos sensores se detienen a la vez (hallazgo 1).
- **CA13 y CA23 no cuadran:** aun quitando los saltos imposibles, su contador de combustible sube 4,2 y 2 veces lo que marca el caudal.

**Hipótesis:** en CA13 y CA23 uno de los dos sensores está descalibrado o registra en otra unidad. Los saltos imposibles del contador de combustible (CA13 llega a unos 2 millones) apuntan a errores de transmisión o de registro.

### Por qué importa

- **Tonelaje.** Cargar el tonelaje correcto, y no menos de lo que se espera, es clave para la productividad. Con cargas bajas hace falta más viajes para mover el mismo material, y se pierde tiempo de carga y combustible. Con la carga promedio de las otras palas, el material de FR01 se habría movido en unos 428 viajes en lugar de 507: **unos 79 viajes de más en el mes (16 %)**. Además, el peso registrado de FR01 sobreestima lo que realmente se movió, así que la producción reportada de esa pala tampoco es correcta.
- **Caudal y combustible.** Tener lecturas consistentes de caudal y combustible es la base para controlar el consumo y para cualquier análisis posterior más especializado: consumo por camión, rendimiento, detección de fugas o planificación del abastecimiento. Todo parte de buenas lecturas, y en estos datos hay sensores con errores y fallas que nadie había detectado: CA04 lleva 19 días sin medir.

### Cómo lo demostré

- **Gráficos y análisis exploratorio (EDA)** en Python con pandas y matplotlib: [01_eda.ipynb](01_eda.ipynb). Cada resultado tiene una observación escrita debajo, y los gráficos principales se exportan a [graficos/](graficos/).
- **Una interfaz para que alguien actúe:** un monitor que convierte cada hallazgo en una regla y avisa cuando aparece.

### La solución: un monitor de lecturas

El monitor revisa los datos cada hora y avisa cuando una lectura deja de ser creíble, para que mantenimiento o la operación actúen sin esperar a un análisis manual.

| Aviso | Cuándo salta | En el mes |
|---|---|---|
| Caudal en cero | En una hora, el camión se mueve y más del 90 % de sus lecturas marca 0 | 1 aviso: CA04 |
| Combustible no cuadra | En una hora, el contador de combustible y el caudal difieren más de 50 % | 10 avisos: CA13 y CA23 |
| Peso no coincide | 3 viajes del mismo turno, pala y destino registran 20 t o más por encima de lo medido | 25 avisos: FR01 y CF06 |

```
datos del mes  →  simulador (hace de camiones)  →  monitor.db  →  detector, cada hora  →  página web
```

**Lo que ve el usuario.** Arriba, la actividad de cada camión durante el mes, con los avisos marcados encima (rojo: caudal en cero; amarillo: combustible no cuadra; morado: peso no coincide). Abajo a la izquierda, el aviso elegido: qué pasó, desde cuándo, **qué hacer** y el gráfico que lo respalda. Abajo a la derecha, el registro de avisos, que se puede marcar como revisado con una nota y descargar en CSV.

![Monitor: vista general con el aviso de caudal en cero de CA04](graficos/monitor_general.png)

Un aviso de peso de FR01: los viajes del aviso, con el peso registrado (círculo vacío) y el medido (punto), y la acción sugerida.

![Monitor: aviso de peso no coincide en FR01](graficos/monitor_peso.png)

Aplicadas al mes completo, las reglas encuentran justo los equipos de los hallazgos. El simulador reproduce el mes como si los camiones enviaran datos en vivo; para usarlo en una mina real bastaría con reemplazarlo por la entrada real de datos. Detalles en [app/README.md](app/README.md).

**Límite:** los umbrales de las reglas los elegí con este mismo mes; hay que probarlos con datos nuevos.

## Metodología

### 1. Ingreso al servidor

Ingresé con las credenciales del reto e identifiqué los motores de base de datos disponibles.

### 2. Conexión a la base de datos

La primera conexión falló por un permiso. El coordinador creó una base con otro nombre y con eso pude entrar.

### 3. Revisión y exportación de los datos

Listé las tablas e identifiqué dos grupos de datos: los ciclos de los camiones (un registro por viaje) y la telemetría (lecturas cada pocos segundos). Los exporté a CSV (`ciclos.csv` y `telemetria.csv`).

### 4. Análisis exploratorio: cómo fui descubriendo los hallazgos

1. **Preparación de los datos.** Leí los CSV en UTF-16, unifiqué los nombres de los camiones entre las dos tablas (`CA-01` frente a `CA01`) y convertí las fechas a formato fecha.
2. **Calidad de los datos.** No hay duplicados. En ciclos casi no hay vacíos; en telemetría faltan sobre todo `cota` (64 %) y `rumbo` (30 %), que no uso.
3. **Los dos pesos.** `toneladas` casi no varía (211 t, desviación de 2,3 t), mientras que `toneladas_reales` tiene mucha más variación. El peso medido supera al registrado en el 95,4 % de los viajes.
4. **Las dos cimas.** El histograma de `toneladas_reales` tiene una cima grande y una corta. Separé los viajes por grupos de peso y los crucé por pala: la cima corta se concentra en FR01.
5. **Viajes que pesan menos de lo registrado.** Si lo normal es llevar más de lo registrado, el problema está en los viajes que llevan menos. Al graficar ese porcentaje por pala, FR01 resalta con el 59 %, frente al 2,2 % o menos del resto.
6. **Evolución en el tiempo.** Con un gráfico por día comprobé que los viajes bajos de FR01 aparecen durante todo el mes, no a partir de una fecha.
7. **Valores del caudal.** El resumen del caudal por camión con `describe()` mostró los negativos de CA13.
8. **Caudal frente a velocidad.** Al comparar los dos a lo largo del mes apareció CA04: se mueve, pero su caudal marca 0 desde el 27 de agosto.
9. **Caudal frente a contador de combustible.** Integré el caudal en el tiempo y lo comparé con el avance del contador de combustible. Al principio parecía que CA03 tampoco cuadraba, pero era por sus huecos sin datos. Para una comparación justa medí los dos sensores en los mismos tramos: lecturas seguidas a menos de 3 minutos, con caudal registrado y sin los saltos imposibles del contador de combustible. Así quedaron CA13 y CA23 como los únicos que no cuadran.

### Qué descarté

- **Que la diferencia general entre los dos pesos fuera una falla.** `toneladas` se comporta como un valor nominal, no como una medición. Por eso me concentré en el caso contrario, que solo ocurre en FR01.
- **Que la anomalía de peso fuera de un camión o de una fecha concreta.** Afecta a los 6 camiones y aparece durante todo el mes.
- **Que CA03 no cuadrara.** Era por sus huecos: tiene 255 h con datos frente a unas 479 h sin datos, y el contador de combustible sigue subiendo durante ellos. Midiendo solo los tramos con datos, cuadra.
- **Que CA04 estuviera sano porque su combustible cuadra.** Cuadra porque los dos sensores dejan de medir a la vez.
- **Los viajes de más de 255 t.** Aparecen en varias palas (hasta el 5,2 % en CF02) sin un patrón claro.
- **El pico de caudal de CA23 (523,5).** Es una lectura puntual, no un comportamiento sostenido.
- **Otros temas del acarreo** (tiempos de ciclo, colas, velocidades). Prioricé dos variables con impacto directo en la operación: el tonelaje y el consumo de combustible.

### 5. Monitor

Convertí cada hallazgo en una regla y construí el monitor ([app/](app/)).

### 6. Presentación

Ordené los hallazgos en una presentación: [infografia.pdf](infografia.pdf).

El uso de IA en cada paso está detallado en [IA.md](IA.md).

## Cómo reproducirlo

Los datos de la mina no están en el repositorio. Para ejecutar todo hay que poner `ciclos.csv` y `telemetria.csv` (exportados del servidor, en UTF-16) en la carpeta `data/`.

```bash
pip install pandas matplotlib jupyter

# Análisis: abrir 01_eda.ipynb y ejecutar todas las celdas (exporta los gráficos a graficos/)

# Gráficos de la presentación
python presentacion/graficos_presentacion.py

# Crear la base del monitor a partir de los CSV (data/mina.db)
python app/crear_base.py

# Las 3 reglas sobre el mes completo
python app/detector.py

# Monitor en el navegador
python app/servidor.py
```

## Estructura del repositorio

```
01_eda.ipynb      análisis exploratorio completo
graficos/         gráficos exportados por el notebook
app/              monitor: simulador, detector, servidor y página web
presentacion/     gráficos de la presentación y el script que los genera
README.md         este documento
infografia.pdf    presentación de los hallazgos
IA.md             qué me dio la IA y qué corregí
```
