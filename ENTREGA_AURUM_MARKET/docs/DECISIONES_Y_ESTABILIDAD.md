# Decisiones y estabilidad de la entrega

Revisión: 27 de noviembre de 2026. Los resultados de referencia proceden de la ejecución Linux/Qdrant nativo identificada en `resultados/configuracion_final.json`. Las verificaciones posteriores son ejecuciones independientes.

## Configuraciones comparadas y cambio de plan

La matriz inicial proponía texto breve frente a texto ampliado con el mismo encoder. La referencia compara E5 denso con E5+BM25 por RRF, incluyendo BM25 como baseline. Esta ampliación añade una comparación real de 64/96/192/384 tokens sobre desarrollo con búsqueda exacta, manteniendo campos, modelo y text[:360]. Se documentan calidad, cobertura, coste y cambios por consulta en [COMPARACION_TRUNCAMIENTO.md](COMPARACION_TRUNCAMIENTO.md).

El híbrido obtiene su mayor nDCG de desarrollo con 96 tokens (0.676057); 96 obtiene 0.676057. Los intervalos pareados describen ocho consultas, sin demostrar generalización. El coste medido es por 256 documentos, no latencia de consulta. El límite 384 cubre el texto construido; no elimina el recorte fijo de 360 caracteres del campo text.

Se conserva la configuración de referencia: título, marca, color y text[:360]; prefijo passage:, consultas con query:, E5 multilingüe 384D ONNX cuantizado, revisión fija, media en tokens válidos y L2, máximo 96 tokens. Los dos CSV ciegos, la configuración y las métricas de referencia permanecen idénticos por SHA-256. No se ejecuta de nuevo la evaluación ciega ni se aplica una variante del experimento.

La latencia final usa una pasada de calentamiento de las ocho consultas y cinco repeticiones (40 muestras por modalidad). Sustituye la propuesta inicial de 5+30. Se guardan muestras y percentiles; se distinguen la inferencia y la recuperación con vectores precalculados. Este tamaño de muestra describe la ejecución, no asegura un p95 de producción.

## Estabilidad comprobada

La auditoría reconstruyó el sistema con los mismos datos, pesos y versiones numéricas principales, en Windows con Qdrant Docker. Coincidieron las huellas completas de vectores y payloads tanto del catálogo base como de la colección de eventos tras reiniciar. También coincidieron los ocho top-10 exactos de desarrollo.

La fidelidad ANN media pasó de 0,975 a 1,0; el nDCG denso pasó de 0,649009 a 0,636516. El híbrido conservó nDCG 0,676057, Recall 0,279228 y MRR 0,916667. Una aproximación puede omitir un vecino exacto y aun así mejorar una relevancia concreta; fidelidad y calidad semántica son medidas distintas.

En los CSV ciegos coincidieron 115/120 pertenencias a top-10 y 97/120 posiciones; las 14 decisiones y candidatos de duplicados coincidieron. Estos recuentos describen estabilidad entre reconstrucciones, no exactitud contra etiquetas ciegas. No se inspeccionaron etiquetas reservadas ni se ajustaron parámetros usando esos resultados.

Se conservan los CSV originales y su configuración. No se promete identidad byte a byte de rankings ANN reconstruidos. Antes de cambiar ef_search, representación o umbral, medir estabilidad y calidad únicamente en desarrollo, registrar otra ejecución y congelar la elección antes de volver a evaluar. Las latencias de Linux y Windows no se comparan como clasificación de proveedores.

## Correcciones tras la auditoría

- Instalación: añadido `-r` al comando de dependencias y comprobación en un entorno virtual vacío.
- Informe: selección de tres fallos observados incluso con fidelidad ANN=1. Si no hay tres casos sustentados, se detiene con un error explícito.
- Pruebas: incorporadas cuatro comprobaciones de integración y regresiones del generador con las dos ejecuciones reales.
- Documentación: entrada oficial y recorrido de clase identificados; matriz actualizada con evidencias por requisito.
- Empaquetado: hashes y ZIP regenerados y verificados contra la carpeta, excluyendo entornos, cachés, datos, credenciales y almacenamiento del motor.

F1=1 en las 14 altas de desarrollo es una medida del ajuste sobre esos mismos ejemplos, con siete positivos y siete negativos. No demuestra generalización. La calidad de los CSV ciegos y la calificación corresponden a la corrección del profesor.
