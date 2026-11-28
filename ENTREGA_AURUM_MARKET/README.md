# Aurum Market

Práctica de búsqueda semántica y gestión de catálogo con E5 multilingüe, Qdrant y BM25. El sistema indexa productos, filtra por marca, compara rankings y procesa eventos de catálogo. Para cumplir R02, la consulta se resuelve con recuperación vectorial y BM25; no usa RAG ni un LLM para generar o reordenar respuestas.

## Requisitos

- Python 3.12
- Docker Desktop o Docker Engine con Compose v2
- uv o pip
- Datos oficiales de alumnado preparados

El modelo ONNX cuantizado se descarga al primer uso y ocupa aproximadamente 118 MB. La inferencia corre en CPU.

## Instalación

Desde esta carpeta, en PowerShell:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements-official.txt
.venv\Scripts\python.exe scripts\preparar_datos.py "RUTA\Aurum-Market-material-oficial.zip"
```

Si ya tienes los datos preparados, omite `preparar_datos.py` y pasa su carpeta a `--data`. El manifiesto valida hashes y recuentos de los nueve archivos de alumnado. No uses archivos reservados del profesorado.

## Ejecución

Inicia Qdrant y reproduce el recorrido oficial en una carpeta nueva:

```powershell
docker compose up -d --wait qdrant
.venv\Scripts\python.exe scripts\reproducir.py --data "RUTA\data\official" --output artifacts\oficial_nuevo
```

La instancia local usa `http://127.0.0.1:16333`. Compose conserva el volumen al parar el servicio; no uses `docker compose down -v` si quieres preservar la base.

Para una búsqueda manual:

```powershell
.venv\Scripts\python.exe scripts\buscar.py artifacts\oficial_nuevo\configuracion_final.json "taladro inalámbrico" --brand Einhell --top 5
```

## Pruebas

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest -q --run-integration --qdrant-url http://127.0.0.1:16333
```

El primer comando ejecuta las pruebas unitarias y de informe. El segundo añade cuatro pruebas de integración y requiere Qdrant activo.

## Evaluación de desarrollo

La referencia utiliza 15.000 productos y ocho consultas con 248 juicios ESCI. Compara BM25, E5 denso y la fusión RRF. nDCG usa ESCI 3/2/1/0; Recall y MRR consideran E/S. La calidad de duplicados se ajustó con 14 altas, por lo que describe ese conjunto y no una validación independiente.

El experimento de truncamiento compara 64, 96, 192 y 384 tokens mediante búsqueda exacta sobre desarrollo. Para repetirlo sin ejecutar consultas ciegas:

```powershell
.venv\Scripts\python.exe scripts\comparar_truncamiento.py --data "RUTA\data\official" --output artifacts\truncamiento_nuevo
```

El estudio mantiene `text[:360]`, usa ocho consultas y no necesita Qdrant. El coste medido es de codificación de 256 documentos, no latencia por consulta. Los resultados están en [COMPARACION_TRUNCAMIENTO.md](docs/COMPARACION_TRUNCAMIENTO.md).

## Estructura

- `src/aurum_market/`: carga de datos, embeddings, métricas, Qdrant y reportes.
- `scripts/`: preparación, reproducción, búsqueda y comparación de truncamiento.
- `tests/`: pruebas unitarias, de informe, empaquetado e integración.
- `resultados/`: informe PDF, rankings de entrega y configuración de referencia.
- `evidencias/`: entradas verificadas, métricas, persistencia, pruebas y comparación de truncamiento.
- `docs/`: matriz de requisitos y decisiones técnicas.

Los datos, las etiquetas reservadas, las credenciales, las cachés y los pesos del modelo no forman parte del ZIP. Los CSV ciegos incluidos son predicciones de la configuración de referencia y esperan la corrección externa; no se ajustaron con sus etiquetas.

## Procedencia

Los datos ESCI proceden de Amazon Science y el modelo es `intfloat/multilingual-e5-small`; sus licencias y fuentes están en [ATRIBUCION_DATOS.md](ATRIBUCION_DATOS.md). He utilizado herramientas de IA como apoyo durante el desarrollo y la revisión del informe. Las cifras se obtuvieron ejecutando el código y se documentan en `evidencias/`.
