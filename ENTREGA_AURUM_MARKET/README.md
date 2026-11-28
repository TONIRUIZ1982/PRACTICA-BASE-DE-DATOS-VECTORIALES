# Aurum Market | búsqueda semántica y control de catálogo

Práctica de Bases de Datos Vectoriales (PontIA). El recorrido oficial no usa cuentas, tokens ni APIs de pago. Los embeddings se calculan localmente, sin enviar consultas ni fichas a un servicio externo. No hay RAG, LLM ni generación de respuestas.

## Ejecutar de principio a fin

**Requisitos:** Python 3.12, uv (o pip), Docker Desktop/Engine con Compose v2 y espacio libre para el modelo, datos y colecciones. La primera ejecución necesita internet para instalar dependencias, obtener Qdrant y descargar los pesos fijos de E5. No hace falta GPU.

Desde **esta carpeta `ENTREGA_AURUM_MARKET`**, en PowerShell. Si estás en la carpeta general, entra primero con `cd ENTREGA_AURUM_MARKET`:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-official.txt
.venv\Scripts\python.exe scripts\preparar_datos.py "RUTA\Aurum-Market-material-oficial.zip"
.venv\Scripts\python.exe scripts\reproducir.py --output artifacts\oficial_nuevo
```

En Linux/macOS, utiliza `.venv/bin/python` y separadores `/`. Con Python/pip en lugar de uv: `python -m venv .venv` y `.venv\Scripts\python.exe -m pip install -r requirements-official.txt`. Si ya tienes los datos oficiales desempaquetados, pasa `--data ruta` a reproducción y búsqueda manual. El manifiesto valida SHA-256 y filas de los nueve archivos de alumnado; no se requieren archivos reservados. Si no tienes el ZIP preparado, el [material del caso](https://drive.google.com/drive/folders/1xmDK-w-DLu_F2KL6W1j-iNqrnrpuHm0w) es la fuente. No añadas la carpeta de profesorado.

La primera corrida puede tardar varios minutos; depende de la CPU y de la conexión. El modelo cuantizado ocupa unos 118 MB, más el tokenizador. Las siguientes ejecuciones reutilizan vectores locales identificados por el modelo y los textos. Usa un directorio de salida nuevo. En Linux también se admite el [binario oficial Qdrant 1.18.2](https://github.com/qdrant/qdrant/releases/tag/v1.18.2) con `--native-binary ruta/qdrant`; ese modo levanta una instancia aislada y la para al terminar.

Por defecto se utiliza `http://127.0.0.1:16333`. Con Compose, conserva el volumen para demostrar persistencia. No ejecutes `docker compose down -v`: elimina la base. Para parar sin borrar, usa `docker compose stop qdrant`. El flujo no borra colecciones. Si el puerto está ocupado, actualiza coherentemente Compose y `$env:QDRANT_URL`. `.env.example` documenta la variable; Python lee el entorno del proceso, no carga `.env` automáticamente. Para un Compose aislado, establece `$env:COMPOSE_FILE` con su ruta absoluta y `$env:QDRANT_URL` con el puerto correspondiente.

## Consulta manual y pruebas

Con Compose aún activo:

```powershell
.venv\Scripts\python.exe scripts\buscar.py artifacts\oficial_nuevo\configuracion_final.json "herramienta inalámbrica para perforar" --brand Einhell --top 5
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest -q --run-integration --qdrant-url http://127.0.0.1:16333
```

La primera orden ejecuta pruebas unitarias y de regresión del informe; la segunda activa cuatro pruebas de integración. Crean colecciones `aurum_practica_test_*` y las conservan para inspección. `pytest.ini` selecciona el `src` de esta entrega, sin depender del paquete docente de la carpeta superior.

Sin resultados devuelve una lista vacía; no genera fichas ni relaja silenciosamente la marca. Si Qdrant no responde, el comando termina con error y un mensaje. Si falla el chequeo del manifiesto, vuelve a obtener el archivo oficial; no ajustes hashes para que coincidan. Si la indexación no termina, inspecciona `docker compose logs qdrant` y no uses artefactos parciales como entrega.

## Qué se midió

- **Ranking:** BM25, E5 denso y E5 + BM25 por fusión de rangos. Se elige el mejor método con componente semántico por nDCG de desarrollo, con Recall de desempate. E/S son positivos para Recall y MRR; nDCG usa ESCI 3/2/1/0. El denominador de Recall incluye todos los positivos juzgados, no solo los diez posibles.
- **Fidelidad ANN:** comparación de IDs con cálculo exacto sobre los mismos vectores unitarios. No confundir fidelidad del índice con relevancia del ranking. En Qdrant, un filtro selectivo puede modificar el plan de consulta.
- **Latencia:** calentamiento, cinco repeticiones, muestras y percentiles. Separa tiempo de consulta a ranking y tiempo de recuperación con embeddings precalculados. Las medidas representan el entorno indicado en la configuración.
- **Duplicados:** Qdrant genera candidatos. Se comparan coseno y una combinación de similitud, coincidencia de marca y solapamiento de título. Se calibra solo en 14 altas de desarrollo y se comprueba también el ID comercial. Las cifras de ajuste no son una estimación independiente.
- **Catálogo:** muestra de 1.500 para prueba rápida, 15.000 para evaluación, filtro de marca nativo y 24 eventos ejecutados dos veces en otra colección. El contenido de esa colección se compara también tras reiniciarla.

La ejecución de referencia compara **E5 denso frente a E5+BM25**, con BM25 como baseline. Se añade un experimento de **64/96/192/384 tokens**, solo con ocho consultas de desarrollo, manteniendo los campos del texto y el encoder. Usa recuperación exacta para aislar el truncamiento de la variación ANN. Sus métricas se guardan aparte. Véanse [resultados del truncamiento](docs/COMPARACION_TRUNCAMIENTO.md) y [decisiones y estabilidad](docs/DECISIONES_Y_ESTABILIDAD.md).

## Comparación de truncamiento sin evaluación ciega

```powershell
.venv\Scripts\python.exe scripts\comparar_truncamiento.py --data ..\data\official --output artifacts\truncamiento_nuevo
```

Este comando abre únicamente el manifiesto, el catálogo completo, las consultas de desarrollo y sus relevancias. No ejecuta consultas ciegas, altas ciegas ni modifica colecciones de Qdrant. Produce rankings, métricas por consulta, comparaciones pareadas, cobertura de tokens, tiempos medidos y hashes de entradas/modelo. Las cachés se distinguen por límite de tokens. Para usar los datos preparados dentro de esta carpeta, cambia `--data` a `data\official`.

La comparación mantiene `text[:360]`; 384 tokens evita el recorte posterior de los textos construidos de este catálogo, pero no representa necesariamente las fichas originales completas. El coste del encoder es la mediana de tres pasadas sobre los mismos 256 documentos tras calentamiento, no una latencia por consulta. Los intervalos bootstrap son descriptivos con solo ocho consultas.

La primera medición de coste presentó una anomalía: 192 tokens tardó más que 384. Se conserva esa medición y se añade una comprobación con el mismo lote y tres rondas de orden alternado, en `evidencias/coste_truncamiento_intercalado.json`. Para repetirla sin recalcular rankings:

```powershell
.venv\Scripts\python.exe scripts\revisar_coste_truncamiento.py --data ..\data\official --experiment artifacts\truncamiento_nuevo\comparacion_truncamiento.json --output artifacts\truncamiento_nuevo\coste_truncamiento_intercalado.json
```

El informe incorpora también este archivo si se encuentra junto a `comparacion_truncamiento.json`. El coste depende del equipo y su carga; no se interpreta como una comparación de latencias de producción.

La entrega conserva los dos CSV ciegos y la configuración de referencia de 96 tokens. El mejor límite observado en desarrollo se documenta como resultado adicional, sin aplicarlo a esas predicciones. Para una reconstrucción completa futura, `scripts/reproducir.py --with-truncation ...` añade el experimento al recorrido general; esa orden general sí incluye evaluación ciega. Para repetir exclusivamente este estudio, utiliza `scripts/comparar_truncamiento.py`.

## Entrega

El directorio de salida contiene los dos CSV ciegos, `metricas_desarrollo.json`, `configuracion_final.json`, `arquitectura.svg`, el informe PDF y la evidencia reproducible de datos, indexación, latencia, filtros, duplicados, errores y cambios. Los negativos del CSV de duplicados dejan vacío `matched_product_id`. No se incluyen etiquetas ciegas, pesos, credenciales ni volúmenes.

**Procedencia:** Shopping Queries Dataset de Amazon Science (ESCI, Apache-2.0), seleccionado por PontIA. Véase `ATRIBUCION_DATOS.md` en los datos oficiales. Modelo: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), licencia MIT. Motor: [Qdrant](https://qdrant.tech/documentation/). He utilizado herramientas de IA como apoyo durante el desarrollo y la revisión del informe. Las cifras se obtuvieron ejecutando el código y están documentadas en `evidencias/`.

### Archivos de esta copia

- **resultados/**: informe PDF con la comparación de truncamiento, diagrama, dos CSV ciegos, métricas y configuración de referencia.
- **evidencias/**: auditoría de entradas, pruebas de ingesta, filtros, latencias, comparación de rankings, calibración de duplicados y doble replay con reinicio verificado.
- **src/**, **scripts/** y **tests/**: código para reproducir la evaluación. La corrida de referencia se hizo en Linux con Qdrant nativo 1.18.2; Compose permite volver a correrla en Windows sin cambiar el flujo.
- **docs/MATRIZ_REQUISITOS.md**: los 59 requisitos, decisiones finales y evidencias de cierre.
- **evidencias/comparacion_truncamiento.json**: experimento adicional completo, con entradas limitadas a desarrollo, resultados por consulta y protocolo.

Reconstruir ANN puede cambiar candidatos y posiciones aun con los mismos vectores. Se conservan los CSV de la ejecución identificada en `configuracion_final.json`; las comprobaciones adicionales se registran aparte. No se ajusta el sistema utilizando consultas ciegas. F1=1 sobre desarrollo no demuestra calidad ciega ni garantiza una calificación.

Para regenerar solo el informe desde las evidencias verificadas:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
.venv\Scripts\python.exe -m aurum_market.report_official resultados --evidence evidencias
```

El generador exige tres fallos observados, aunque la fidelidad ANN sea 1. Si faltan evidencias, informa del problema; no inventa ejemplos. Guarda los casos seleccionados en `casos_error_informe.json`. Incorpora el estudio adicional si encuentra `comparacion_truncamiento.json` en los resultados o las evidencias. Para añadir una nueva repetición, copia ese JSON desde la salida del experimento antes de regenerar el informe.

Después de cualquier cambio validado, regenera hashes y ZIP con `.venv\Scripts\python.exe scripts\empaquetar.py --output ..\Entrega_Aurum_Market.zip`. El empaquetador incluye solo los directorios de entrega y comprueba cada archivo del ZIP contra la carpeta antes de sustituir el archivo de destino. La instalación y las cachés locales quedan excluidas.

Si has recibido esta carpeta dentro del proyecto existente, puedes usar los datos que ya están en él, sin duplicarlos: pasa <code>--data ..\data\official</code> a <code>scripts/reproducir.py</code>. Para validar los resultados exportados, ejecuta <code>python scripts/verificar_entrega.py resultados --evidence evidencias --data ..\data\official</code>. Cambia la ruta si has movido los datos. En el informe, los resultados con etiquetas corresponden exclusivamente a desarrollo; los CSV ciegos generan predicciones a la espera de la corrección de PontIA.
