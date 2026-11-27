# Comparación de truncamiento sobre desarrollo

Experimento ejecutado el 27 de noviembre de 2026. Alcance: 15.000 productos, ocho consultas de desarrollo y 248 juicios ESCI. No se han ejecutado consultas ni altas ciegas para este estudio.

## Protocolo fijo

Se comparan 64, 96, 192 y 384 tokens, incluyendo tokens especiales. Se conserva el mismo E5 multilingüe cuantizado de 384 dimensiones, revisión y pesos, prefijos query:/passage:, pooling y L2. El texto sigue siendo título + marca + color + text[:360]. El máximo observado de ese texto construido es 361 tokens; 384 evita el recorte posterior del tokenizador, pero no recupera los caracteres eliminados por text[:360].

La recuperación densa es coseno exhaustivo en float64 sobre los 15.000 vectores; se resuelven empates por product_id. El híbrido conserva RRF con constante 60, pesos 1,0 denso y 0,65 BM25 y 40 candidatos por modalidad. BM25 no varía. Así se aísla el efecto de la representación de las variaciones de HNSW. Estas cifras no se presentan como un nuevo benchmark ANN.

nDCG@10 usa ESCI 3/2/1/0 y ganancia 2^rel−1; Recall y MRR consideran relevantes E/S. Se hace media macro sobre las ocho consultas. Los no juzgados no aportan ganancia, sin afirmar que sean irrelevantes. Se conservan métricas y rankings por consulta en el JSON del experimento.

## Calidad medida

| Tokens | Método | nDCG@10 | Recall@10 | MRR@10 |
|---:|---|---:|---:|---:|
| 64 | Denso exacto | 0.622433 | 0.254531 | 0.791667 |
| 64 | Exacto + BM25 | 0.651662 | 0.272452 | 0.937500 |
| 96 | Denso exacto | 0.636516 | 0.261277 | 0.895833 |
| 96 | Exacto + BM25 | 0.676057 | 0.279228 | 0.916667 |
| 192 | Denso exacto | 0.635315 | 0.240836 | 0.875000 |
| 192 | Exacto + BM25 | 0.672256 | 0.282434 | 0.900000 |
| 384 | Denso exacto | 0.637200 | 0.244407 | 0.875000 |
| 384 | Exacto + BM25 | 0.662547 | 0.279228 | 0.900000 |

BM25 fijo: nDCG 0.550614, Recall 0.226326 y MRR 0.937500.

## Cobertura y coste medido

| Tokens | Documentos truncados | % del catálogo | Mediana ms / 256 documentos | Coste relativo a 96 |
|---:|---:|---:|---:|---:|
| 64 | 13895 | 92.63 | 1725.5 | 0.59× |
| 96 | 12536 | 83.57 | 2911.5 | 1.00× |
| 192 | 242 | 1.61 | 13900.0 | 4.77× |
| 384 | 0 | 0.00 | 6198.9 | 2.13× |

Coste: muestra fija de 256 documentos elegida con semilla 42; una pasada de calentamiento y tres medidas, lotes de 24 y cuatro hilos de CPU. La mediana corresponde a codificar 256 documentos, no a latencia de consulta. Se guardan muestras e IDs. El orden de ejecución fue 96, 64, 192, 384; condiciones del equipo y orden pueden afectar estos tiempos, que no constituyen una prueba de carga. Las consultas tienen entre 9 y 14 tokens, no sufren truncamiento y sus vectores coinciden exactamente entre variantes.

Los vectores de catálogo a 96 tokens se reutilizaron de la caché existente. Su coste se midió por separado con el encoder: no se compara una lectura de caché con una inferencia. El JSON distingue cache_load_or_encode_seconds de encoding_256_documents_ms.

### Comprobación del coste con orden alternado

La medición inicial no fue monótona: 192 tokens tardó más que 384. Se conserva íntegra y se añade una comprobación sobre los mismos 256 documentos, con los cuatro encoders precargados, una pasada de calentamiento por condición y tres rondas de orden permutado (semilla 42). No se recalculan rankings ni se ejecuta evaluación ciega.

| Tokens | Mediana alternada ms / 256 documentos | Muestras ms |
|---:|---:|---|
| 64 | 2370.2 | 2511.7, 2267.8, 2370.2 |
| 96 | 3779.3 | 4047.2, 3779.3, 3268.4 |
| 192 | 7022.8 | 8052.8, 7022.8, 6763.0 |
| 384 | 7715.7 | 7715.7, 7499.0, 8706.6 |

Ambas mediciones quedan registradas. La diferencia entre sesiones confirma que no debe interpretarse el orden observado como una propiedad universal del límite de tokens. El coste y su variabilidad son descriptivos de este equipo; la decisión de calidad se basa en los rankings y no depende de esos tiempos. El script revisar_coste_truncamiento.py permite repetir este ensayo por separado.

## Comparación pareada del híbrido frente a 96

| Tokens | Δ nDCG@10 | Gana / empata / pierde | Intervalo bootstrap 95 % |
|---:|---:|---|---|
| 64 | -0.024395 | 2 / 1 / 5 | [-0.063248, +0.011929] |
| 192 | -0.003801 | 2 / 1 / 5 | [-0.037405, +0.031713] |
| 384 | -0.013510 | 1 / 2 / 5 | [-0.039284, +0.006776] |

Intervalos descriptivos de 10.000 remuestreos pareados de consultas, semilla 42. Ocho consultas no permiten demostrar generalización. La comparación de varias variantes y la elección del máximo usan los mismos datos de desarrollo; no son una validación independiente.

### Por consulta: 96 frente a 192 tokens

La alternativa mostrada es la mejor distinta de 96 según nDCG, Recall y menor longitud como desempates.

| Consulta | nDCG 96 | nDCG 192 | Cambio |
|---|---:|---:|---:|
| base tapizada 160x200 sin patas | 0.689388 | 0.686105 | -0.003283 |
| botines marrones mujer tacon medio | 0.518181 | 0.502881 | -0.015301 |
| convertibles 2 en 1 portátil tactil | 0.820850 | 0.914857 | +0.094007 |
| cámaras bridge baratas | 0.468348 | 0.487435 | +0.019086 |
| disfraz halloween talla grande hombre | 0.120696 | 0.118767 | -0.001929 |
| estantes sin taladro habitacion | 0.889954 | 0.861138 | -0.028817 |
| funda ipad air 4 sin tapa | 0.901036 | 0.806866 | -0.094170 |
| lentejas sin gluten | 1.000000 | 1.000000 | +0.000000 |

## Decisión y alcance

El mejor límite observado por nDCG de desarrollo es 96 tokens para el híbrido (0.676057) y 384 para el denso exacto. La regla de comparación se fijó como nDCG, luego Recall y finalmente el menor límite. Debe valorarse conjuntamente con coste, cobertura y diferencias por consulta; no se deduce que más texto siempre mejore el ranking.

La configuración de referencia permanece en 96 tokens por la restricción expresa de conservar la evaluación ciega. No se ha promovido ninguna variante ni reexportado sus predicciones. Se comprueban las huellas SHA-256 de los dos CSV ciegos, configuracion_final.json y metricas_desarrollo.json contra las guardadas antes del experimento. Los cuatro archivos permanecen idénticos.

El estudio adicional no sustituye los resultados de la ejecución Linux/Qdrant de referencia. Los cierres previos y sus pruebas de 14 casos describen esa etapa histórica; cierre_truncamiento.json y pruebas_truncamiento.xml documentan esta ampliación con 18 pruebas. No hay una nota oficial calculada ni etiquetas ciegas utilizadas.

## Reproducir exclusivamente este experimento

Desde ENTREGA_AURUM_MARKET, con las dependencias instaladas y la ruta del catálogo adaptada:

```powershell
.venv\Scripts\python.exe scripts\comparar_truncamiento.py --data ..\data\official --output artifacts\truncamiento_nuevo
```

El directorio de salida debe ser nuevo. Solo se leen el manifiesto y tres archivos de alumnado: catalogo_productos.csv.gz, consultas_desarrollo.csv y relevancias_desarrollo.csv. No necesita Qdrant. Los hashes de esos archivos, del modelo y del tokenizador están en el protocolo. En una instalación nueva puede descargar los pesos fijados; las fichas y consultas se procesan localmente.

Para incorporar esa repetición al informe, copiar comparacion_truncamiento.json a evidencias y ejecutar el comando de regeneración del README. No usar el recorrido general reproducir.py si se quiere evitar una nueva ejecución de las consultas ciegas.

Evidencias distribuidas: evidencias/comparacion_truncamiento.json, evidencias/verificacion_truncamiento.json, evidencias/pruebas_truncamiento.xml y evidencias/cierre_truncamiento.json.
