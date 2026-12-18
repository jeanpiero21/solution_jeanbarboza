# Uso de IA

**Herramientas:** Claude y ChatGPT.

Usé la IA como apoyo en casi todos los pasos de la metodología. En cada uno detallo qué me dio, dónde no resolvió el problema y qué decidí yo.

## Apoyo en la metodología

### 1. Ingreso al servidor

Le pedí a Claude los comandos para entrar al servidor y acceder a la API. Con ellos pude ingresar e identificar qué motores de base de datos había en el servidor.

### 2. Conexión a la base de datos

La conexión a la base de datos falló, y en este punto la IA no me dio la solución. Busqué el error en Google y en Stack Overflow: hacía falta habilitar un permiso. Se lo comuniqué al coordinador del proceso, que creó una base de datos con otro nombre, y con eso logré entrar.

### 3. Revisión de los datos

Me apoyé en la IA para los comandos que listan las tablas y muestran su contenido. Así identifiqué dos grupos de datos: los ciclos de los camiones y la telemetría. Después los exporté a CSV (`ciclos.csv` y `telemetria.csv`) para analizarlos.

### 4. Análisis (EDA)

El EDA lo guié yo: decidí qué revisar en cada paso y cómo interpretar lo que salía.

Al principio no tenía claro qué priorizar. Para eso usé ChatGPT como lluvia de ideas sobre los principales problemas del acarreo en minería, y con eso elegí por dónde empezar a buscar.

Cómo se repartió el trabajo en el análisis:

- **Lectura de los archivos:** los CSV venían en codificación UTF-16 y había que interpretarla para poder leerlos. La IA me dio los comandos para hacerlo; la estructura del notebook y la forma de cargar y preparar los datos fueron mías.

- **Nombres de los camiones:** las etiquetas no coincidían entre los dos archivos por un guion (`CA-01` en telemetría, `CA01` en ciclos). La IA me señaló la diferencia, yo la comprobé en los datos y luego implementé la corrección: quitar el guion para que los camiones tengan la misma etiqueta en ambos.

- **Tipos de dato:** mostré los tipos de cada columna y la mayoría venía como texto (`object`). Lo principal era corregir las fechas, para poder calcular tiempos entre ellas. La IA me sugirió el formato para convertirlas (`ISO8601`) y yo apliqué la conversión a todas las columnas de fecha de ambas tablas.

- **Vacíos y duplicados:** validé las columnas de ambas tablas, los datos faltantes y los duplicados. No hay duplicados. En ciclos los vacíos son mínimos, pero en telemetría hay varios faltantes, sobre todo en `cota` (64 %) y `rumbo` (30 %), que no uso en el análisis.

- **Los dos pesos:** había dos columnas de toneladas (`toneladas` y `toneladas_reales`) y no estaba claro en qué se diferenciaban. Al compararlas vi que `toneladas` tiene un rango corto y casi no varía, mientras que `toneladas_reales` tiene mucha más variación en mínimos, máximos y desviación estándar.

- **Diferencia entre los pesos:** calculé la diferencia entre `toneladas_reales` y `toneladas` para ver cómo se comportaba. Concluí que casi siempre `toneladas_reales` es mayor: pasa en el 95,4 % de los viajes, por 22,6 t en promedio. Los pocos casos al revés fueron los que me llevaron a seguir investigando.

- **Distribución de los pesos:** para analizar mejor la distribución grafiqué histogramas de ambas columnas. Se ve que `toneladas` está muy acotada, mientras que `toneladas_reales` tiene más variación, con casos atípicos: un grupo de viajes bajo 200 t y algunos en 0.

- **Las dos cimas:** en el histograma de `toneladas_reales` se ven dos cimas, una grande y una corta. Analicé la cima corta para ver si respondía a algún patrón o era aleatoria. Separé los viajes en grupos y los crucé por pala: la cima corta se concentra en FR01, donde el 39 % de los viajes pesa menos de 200 t.

- **Peso registrado mayor que el medido:** con apoyo de Claude armé un gráfico por pala con el porcentaje de viajes en que el peso registrado supera al medido. FR01 es la excepción: le pasa en el 59 % de sus viajes, y en las demás palas en el 2 % o menos.

- **Evolución en el tiempo:** quise saber si los viajes bajos de FR01 empezaban después de una fecha o eran continuos, porque una fecha de inicio apuntaría a un cambio puntual, como una calibración. Con un gráfico por día vi que aparecen durante todo el mes, desde el primer día de datos, aunque su cantidad varía mucho de un día a otro.

- **Valores del caudal:** al ver valores negativos en un gráfico, me di cuenta de que faltaba revisar el caudal con `describe()`, igual que hice con los pesos. El resumen por camión muestra que CA13 es el único con caudal negativo (2.841 lecturas), algo físicamente imposible.
- **Caudal en el tiempo:** analicé el caudal de cada camión a lo largo del mes para ver su comportamiento a largo plazo, y lo comparé con la velocidad. Así encontré que el caudal de CA04 queda en 0 desde el 27 de agosto aunque el camión sigue moviéndose.
- **Caudal y contador de combustible:** quise corroborar si el caudal y el contador de combustible cuentan lo mismo. Para eso integré el caudal en el tiempo y lo comparé con el avance del contador. En algunos camiones coincidieron y en otros no. Con apoyo de Claude ajusté la comparación para usar solo los tramos con datos: así CA03, que parecía no cuadrar por sus huecos sin datos, sí cuadra, y quedan solo CA13 y CA23 como camiones que no cuadran.

- **Afinar y documentar el notebook:** al final usé Claude para afinar el notebook y documentarlo mejor. Me ayudó a ordenar las secciones con títulos, a escribir una observación después de cada resultado y a revisar los cálculos contra los datos. En esa revisión corregimos afirmaciones que no eran exactas: por ejemplo, que el peso medido supera al registrado "casi siempre" (95,4 %) y no "siempre", y que CA04 cuadra solo porque sus dos sensores de combustible se detienen a la vez.

### 5. Monitor (la solución)

La idea de la interfaz fue mía, igual que sus requerimientos y su estructura: qué avisos debía mostrar y cómo se organiza. La IA me apoyó en la implementación del código: simulador, detector, servidor y página web.

### 6. Presentación de los hallazgos

Usé Claude para ordenar los tres hallazgos en una presentación, recalcular sus cifras desde los datos y rehacer dos gráficos en un formato más claro. Los hallazgos son los que encontré en el análisis.

## Dudas que me resolvió

- **Cómo funciona el proceso de acarreo:** no conocía la operación minera en detalle. La IA me explicó qué es el carguío, qué hace la pala y cómo se compone el ciclo de un camión: llega al punto de carguío, la pala lo carga, viaja a la descarga y vuelve vacío. Con eso pude entender qué representaba cada columna de los datos.
- **Qué priorizar en el análisis:** con tantas variables, las comparaciones posibles eran muchas. La IA me ayudó a ver cuáles eran las más relevantes para la operación, y yo decidí concentrarme en dos: el tonelaje transportado y el consumo de combustible.
