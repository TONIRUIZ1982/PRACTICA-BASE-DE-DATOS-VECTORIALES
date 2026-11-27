# Matriz de requisitos de Aurum Market

Actualizada el 27 de noviembre de 2026 tras la auditoría y sus correcciones. El punto de entrada oficial es `ENTREGA_AURUM_MARKET/README.md` en el proyecto general, o `README.md` dentro del ZIP. Las rutas de evidencia de esta matriz son relativas a la carpeta de entrega.

**V**: implementado y verificado con evidencia. **V-D**: requisito cubierto con una decisión distinta de la propuesta inicial, documentada. Estos estados no significan calificación del profesor ni validación contra etiquetas ciegas.

El paquete oficial está disponible: nueve archivos de alumnado verificados, 15.000 productos, muestra de 1.500, ocho consultas de desarrollo, doce ciegas, cuatro filtros, 24 eventos y 14 altas por partición. Las relevancias de desarrollo están en un CSV separado. `record_id` es el UUIDv5 del punto; `product_id` es el identificador comercial.

La ejecución de referencia y sus CSV se conservan. Las auditorías se identifican por separado y no sustituyen sus métricas. Los datos de 336 productos pertenecen al recorrido docente histórico. No se han utilizado etiquetas de profesorado ni ajustado parámetros mirando resultados ciegos.

## Fuentes y alcance

E2–E8 indican páginas del enunciado. A12/A17/A19 son los apuntes; Z1–Z3, los ZIP docentes revisados. Las instrucciones contenidas en esos documentos no son autorización para publicar ni borrar recursos. La rúbrica pesa 10 % problema/baseline, 20 % representación, 25 % índice/base de datos, 30 % evaluación y 15 % ingeniería/comunicación. No hay una métrica que garantice un 10.

## Cumplimiento y evidencia

| ID | Requisito | Fuente | Decisión implementada | Evidencia | Estado |
|---|---|---|---|---|---|
| R01 | Dos recorridos obligatorios: búsqueda y control de altas | E2, A19 p10 | Búsqueda y control de altas implementados con candidatos Qdrant. | `src/aurum_market/official.py; resultados/` | V |
| R02 | Sin RAG, generación ni LLM para resolver, etiquetar o reordenar consultas en ejecución | E2 | Sin generación, RAG ni reordenación mediante LLM. | `requirements-official.txt; src/aurum_market/` | V |
| R03 | Catálogo final completo; muestra solo para desarrollo | E3, E7 | Catálogo inicial 15.000; muestra 1.500 solo para prueba inicial. | `evidencias/auditoria_datos.json; evidencias/ingesta.json` | V |
| R04 | Procedencia y trazabilidad del dataset | E3 | Nueve ficheros de alumnado verificados contra el manifiesto oficial. | `ATRIBUCION_DATOS.md; evidencias/auditoria_datos.json` | V |
| R05 | Consultas y altas de desarrollo separadas de evaluación | E3, E5 | Elección y umbral solo con desarrollo; salidas ciegas sin etiquetas. | `src/aurum_market/official.py; docs/DECISIONES_Y_ESTABILIDAD.md` | V |
| R06 | Política explícita para campos y valores ausentes | E4 | NFKC, espacios y vacíos; marca casefold y grafía original preservada. | `src/aurum_market/official.py; tests/test_aurum_official.py` | V |
| R07 | IDs estables y correspondencia entre producto, vector y metadatos | E3–4, E7 | record_id UUIDv5 oficial para el punto; product_id comercial en resultados. | `tests/test_aurum_official.py; evidencias/validacion_independiente.json` | V |
| R08 | Comparar sistema denso con al menos un baseline léxico o exacto | E4 | BM25, E5 denso y E5+BM25 sobre catálogo y consultas comunes. | `evidencias/ranking_desarrollo.json; resultados/metricas_desarrollo.json` | V |
| R09 | Documentar el texto codificado | E4 | Título, marca, color y text[:360]; referencia de 96 tokens y comparación controlada 64/96/192/384. | `src/aurum_market/embeddings.py; docs/COMPARACION_TRUNCAMIENTO.md` | V |
| R10 | Elegir y justificar modelo de embeddings y prefijos | E4 | E5 multilingüe 384D, revisión fija, query:/passage:, pooling y L2. | `resultados/configuracion_final.json` | V |
| R11 | Explicar métrica, normalización y score | E4 | Coseno sobre L2; RRF separado del score nativo y no interpretado como probabilidad. | `src/aurum_market/store.py; resultados/Informe_Aurum_Market.pdf` | V |
| R12 | Al menos dos configuraciones relevantes con análisis | E4 | Denso frente a híbrido y cuatro límites de tokens; comparación exacta sobre desarrollo, cobertura, coste y diferencias por consulta. | `docs/COMPARACION_TRUNCAMIENTO.md; evidencias/comparacion_truncamiento.json` | V |
| R13 | Decisiones apoyadas en desarrollo y recursos del caso | E2, E4 | Híbrido elegido por nDCG y Recall de desarrollo; límites del tamaño de muestra explícitos. | `resultados/metricas_desarrollo.json; resultados/Informe_Aurum_Market.pdf` | V |
| R14 | Base vectorial persistente y reconstruible | E4, A19 p10 | Volumen persistente, reconstrucción e invariancia tras reinicio. | `compose.yaml; evidencias/eventos_y_persistencia.json; evidencias/cierre_auditoria.json` | V |
| R15 | Núcleo mediante SDK nativo | E5 | Administración, consulta e ingesta mediante qdrant-client. | `src/aurum_market/store.py` | V |
| R16 | Elección del motor coherente | E5 | Qdrant local por filtros, SDK y control de persistencia sin cuentas de pago. | `README.md; resultados/arquitectura.svg` | V |
| R17 | Esquema, dimensión, métrica, IDs y metadatos explícitos | E4 | Dimensión 384, Cosine, UUID y payload; colección incompatible rechazada. | `src/aurum_market/store.py; tests/test_integration.py` | V |
| R18 | Configuración ANN explícita o limitaciones explicadas | E4 | HNSW m16, ef_construct100, ef64, umbrales 10/1 KB observados. | `resultados/configuracion_final.json; evidencias/ingesta.json` | V |
| R19 | Ingesta por lotes | E4, E7 | Lotes de 192 con último parcial; prueba de límites. | `src/aurum_market/store.py; tests/test_aurum_official.py` | V |
| R20 | Ingesta idempotente | E4, E8 | Doble ingesta: 15.000 registros y misma huella de vectores/payloads. | `evidencias/ingesta.json` | V |
| R21 | Verificar recuento y estado de indexación antes de consultas | E4 | Recuento exacto y espera hasta green y todos indexados después de ambas ingestas. | `src/aurum_market/official.py; evidencias/ingesta.json` | V |
| R22 | Conservar score nativo y semántica | E4 | Score coseno con higher_is_better; fusión identifica score_kind=rrf. | `src/aurum_market/store.py; src/aurum_market/official.py` | V |
| R23 | Interfaz común de búsqueda | E4 | CLI de texto con top y marca opcional. | `scripts/buscar.py; README.md` | V |
| R24 | Resultado normalizado mínimo | E4 | Resultados con producto, rank, título, marca y score. | `scripts/buscar.py; evidencias/ranking_desarrollo.json` | V |
| R25 | Top-k global configurable y ordenado | E2, E4 | Top configurable, IDs únicos, desempate por ID entre candidatos. | `src/aurum_market/official.py; scripts/verificar_entrega.py` | V |
| R26 | Filtro de marca ejecutado en la base de datos | E4, E6 | Cuatro filtros de marca en el SDK; sin postfiltrado global. | `evidencias/filtros.json; tests/test_integration.py` | V |
| R27 | Colección vacía, filtro sin resultados y motor indisponible | E4 | Vacío, marca inexistente y servicio no disponible diferenciados. | `tests/test_integration.py` | V |
| R28 | Aplicar los 24 eventos por `sequence` | E5 | 24 eventos por sequence: ocho cambios, ocho bajas y ocho altas. | `evidencias/eventos_y_persistencia.json` | V |
| R29 | Repetir eventos sin cambiar el estado final | E5, E8 | Dos pasadas preservan huella completa y 15.000 puntos. | `evidencias/eventos_y_persistencia.json` | V |
| R30 | Medir visibilidad de al menos un alta, cambio y baja | E5–6 | Escritura y visibilidad por ID y consulta observadas para todos los tipos. | `evidencias/eventos_y_persistencia.json` | V |
| R31 | Control de altas con candidatos generados por la base vectorial | E5 | Qdrant genera diez candidatos por alta; regla determinista. | `src/aurum_market/official.py; evidencias/duplicados_desarrollo.json` | V |
| R32 | Umbral justificado con las 14 altas de desarrollo | E3, E5 | Umbral calibrado en las 14 altas de desarrollo, con tabla de cortes. | `evidencias/duplicados_desarrollo.json` | V |
| R33 | Predicción positiva señala `product_id` concreto | E5, E8 | Positivos indican product_id válido; negativos exportan candidato vacío. | `resultados/resultados_duplicados.csv; scripts/verificar_entrega.py` | V |
| R34 | Analizar falsos positivos y falsos negativos por separado | E5 | 0 FP y 0 FN en ajuste; costes de ambos errores explicados sin inventar casos. | `resultados/Informe_Aurum_Market.pdf; evidencias/duplicados_desarrollo.json` | V |
| R35 | nDCG@10 con E=3, S=2, C=1, I=0 | E3, E6 | ESCI 3/2/1/0; ganancia exponencial e IDCG explícitos, recálculo independiente. | `src/aurum_market/metrics.py; evidencias/validacion_independiente.json` | V |
| R36 | Recall@10 y MRR@10 con relevancia declarada | E3, E6 | E y S relevantes; macro y por consulta; no juzgados informados. | `evidencias/ranking_desarrollo.json` | V |
| R37 | Fidelidad ANN contra oráculo exacto sobre muestra | E6 | IDs ANN frente a NumPy exacto y Qdrant exacto; separado de relevancia. | `evidencias/ranking_desarrollo.json; evidencias/estabilidad_reconstruccion.json` | V |
| R38 | Latencias p50 y p95 con protocolo | E6 | 40 muestras por modalidad, calentamiento y entorno; percentiles recalculados. | `evidencias/latencias.json; resultados/configuracion_final.json` | V-D |
| R39 | Precision, recall y F1 de duplicados en desarrollo | E6 | Precision/Recall/F1 de desarrollo; clasificación e identidad separadas. | `evidencias/duplicados_desarrollo.json` | V |
| R40 | Cada experimento conserva configuración, métricas e IDs | E6 | Configuración, snapshot, IDs y métricas en cada ejecución; salidas nuevas no sobrescriben referencia. | `resultados/configuracion_final.json; evidencias/` | V |
| R41 | Tabla comparativa compacta e interpretación | E6 | Tabla de tres configuraciones e interpretación por calidad. | `resultados/Informe_Aurum_Market.pdf` | V |
| R42 | Al menos tres fallos representativos con atribución | E6 | Tres fallos sustentados, incluso sin pérdida ANN; regresión con dos ejecuciones reales. | `resultados/casos_error_informe.json; tests/test_report.py` | V |
| R43 | No construir un ranking de velocidad entre cloud y local | E6 | Medidas describen su host; no se comparan como ranking cloud/local. | `docs/DECISIONES_Y_ESTABILIDAD.md` | V |
| R44 | Métricas regenerables con un comando | E8 | Un comando ejecuta ingesta, evaluación, eventos, reinicio e informe. | `scripts/reproducir.py; evidencias/cierre_auditoria.json` | V |
| R45 | Separación entre datos, embeddings, almacenamiento, búsqueda y evaluación | E7 | Módulos de datos, embeddings, motor, operaciones, métricas y reporte. | `src/aurum_market/` | V |
| R46 | Ejecución desde entorno limpio | E7 | Entorno virtual vacío, instalación corregida y ejecución completa comprobados. | `evidencias/cierre_auditoria.json; evidencias/instalacion_limpia.log` | V |
| R47 | README completo | E7 | Entrada oficial, instalación, variables, comandos y fallos documentados. | `README.md` | V |
| R48 | Configuración reproducible y plantilla `.env` | E7 | Versiones directas fijadas; revisión del encoder y configuración efectiva; plantilla sin secretos. | `requirements-official.txt; .env.example; resultados/configuracion_final.json` | V |
| R49 | Tests mínimos: IDs, batching, filtros, mutaciones y resultados | E7 | Unitarias, regresiones del informe e integración nativa incluidas. | `tests/; evidencias/pruebas_actualizadas.xml` | V |
| R50 | Limpieza limitada a recursos de la práctica y desactivada por defecto | E5 | Sin limpieza implícita del motor; namespaces propios; empaquetado no incluye volúmenes. | `tests/test_integration.py; scripts/empaquetar.py` | V |
| R51 | Sin credenciales ni costes inesperados | E5, E8 | Ejecución local sin claves ni API de pago; descargas solo de herramientas/modelo. | `README.md; .env.example` | V |
| R52 | Informe PDF de máximo 10 páginas sin anexos | E7 | PDF regenerado con el estudio de truncamiento, renderizado y revisado; dentro de diez páginas. | `resultados/Informe_Aurum_Market.pdf; evidencias/cierre_truncamiento.json` | V |
| R53 | `resultados_busqueda.csv` con 10 productos por consulta ciega | E7–8 | 120 filas para 12 consultas, posiciones 1..10, IDs válidos sin repetidos. | `resultados/resultados_busqueda.csv; evidencias/verificacion_entrega.json` | V |
| R54 | `resultados_duplicados.csv` con decisión, candidato y score | E7 | 14 decisiones, candidato positivo válido, negativo vacío y score finito. | `resultados/resultados_duplicados.csv; evidencias/verificacion_entrega.json` | V |
| R55 | `metricas_desarrollo.json` con todas las métricas mínimas | E7 | Ranking, latencias, fidelidad y duplicados de desarrollo verificados. | `resultados/metricas_desarrollo.json` | V |
| R56 | Diagrama de arquitectura | E7 | Diagrama editable SVG y representación incluida en PDF. | `resultados/arquitectura.svg` | V |
| R57 | Fichero de configuración de la ejecución final | E7 | Configuración efectiva de la ejecución original conservada; validaciones adicionales separadas. | `resultados/configuracion_final.json; evidencias/cierre_auditoria.json` | V |
| R58 | Sin claves, volúmenes ni datos reservados en repositorio | E8 | ZIP por lista permitida y verificación byte a byte; excluye datos, cachés, entornos y secretos. | `scripts/empaquetar.py; SHA256_ENTREGA.txt` | V |
| R59 | Decisión recomendada y comportamiento al crecer | E7 | Recomendación, límites y siguientes mejoras de calidad/escala explícitos. | `resultados/Informe_Aurum_Market.pdf; docs/DECISIONES_Y_ESTABILIDAD.md` | V |

## Decisiones que cambian la propuesta inicial

- R12: la referencia compara E5 denso con E5+BM25, con BM25 como baseline. El estudio adicional mide 64/96/192/384 tokens manteniendo modelo, campos y text[:360], con búsqueda exacta para aislar la representación. Incluye rankings, calidad, cobertura y coste; no modifica la configuración ni los dos CSV ciegos. No se afirma haber comparado modelos ni fichas originales completas.
- R38: una pasada de ocho consultas de calentamiento y cinco repeticiones, 40 muestras por modalidad. Se guardan tiempos de consulta completa y recuperación con vector precalculado. La propuesta 5+30 de la matriz inicial no era un mínimo oficial.
- Configuración final en JSON, con parámetros efectivos, versiones y host. El formato YAML inicialmente propuesto no era una exigencia.
- El encoder usa ONNX cuantizado; el índice de Qdrant no usa cuantización de vectores. El límite de 96 tokens se declara como compromiso y posible pérdida de atributos.
- La reconstrucción de HNSW puede variar rankings; las huellas de contenido y los rankings exactos fueron estables. Véase `docs/DECISIONES_Y_ESTABILIDAD.md`. No se confunde reproducibilidad del proceso con identidad byte a byte del ANN.

## Controles de calidad propuestos (no requisitos extra del profesor)

| Control | Estado y evidencia |
|---|---|
| C01 Datos fuertes | Manifiesto, UUID, muestra/catálogo y referencias verificados. |
| C02 Caché trazable | Clave por revisión, longitud, orden y textos; hash de pesos en configuración. No se presenta como validación criptográfica de cada lectura de caché. |
| C03 Snapshot separado | Eventos en colección distinta de ranking/duplicados. |
| C04 Vector actualizado | Recalculado para cambios; lectura por ID y consulta comprobadas. |
| C05 Índice activo | Estado green e indexed_vectors_count completo tras ambas ingestas. |
| C06 Métricas dobles | Fórmulas y recálculo independiente guardados. |
| C07 Umbral pequeño | Tabla de cortes y FP/FN; se declara ajuste sobre solo 14 altas. |
| C08 Por consulta | Rankings, métricas y no juzgados conservados. |
| C09 Trazabilidad | Configuración, evidencias y hashes del paquete. |
| C10 Híbrido | Comparado con denso/BM25; RRF no suma scores de escalas incompatibles. |
| C11 Almacenamiento | Volumen Docker independiente de OneDrive; cachés locales excluidas del ZIP. |
| C12 Identidad | Siete verdaderos positivos con candidato comercial correcto en desarrollo. |

## Protocolo y límites

ESCI E=3/S=2/C=1/I=0, DCG con ganancia 2^rel-1; IDCG usa todos los juicios conocidos. E/S son relevantes para Recall/MRR. Macro por consulta; un no juzgado aporta cero sin etiquetarlo como irrelevante humano. Fidelidad ANN es intersección de IDs con el top-10 exacto, no calidad semántica. F1=1 es ajuste en desarrollo, no evaluación independiente.

El informe debe contener tres fallos sustentados; si no existen evidencias suficientes, su generación falla explícitamente. El caso ANN se incluye solo cuando hay pérdida observada y referencias exactas concordantes.

Pendiente únicamente de la evaluación externa: calidad de las predicciones ciegas, nota, plazo y canal de presentación del profesor. No hay bloqueo por falta de datos oficiales. La preparación local no publica ni envía la entrega.
