# Aurum Market · Bases de datos vectoriales

Proyecto de búsqueda semántica y control de catálogo con E5 multilingüe, Qdrant y BM25. El catálogo evaluado contiene 15.000 productos; las métricas etiquetadas corresponden a ocho consultas de desarrollo y 248 juicios ESCI.

## Entrega

- [ZIP listo para entregar](Entrega_Aurum_Market.zip) — SHA-256 en `Entrega_Aurum_Market.zip.sha256`.
- [Informe PDF](ENTREGA_AURUM_MARKET/resultados/Informe_Aurum_Market.pdf).
- [Guía de instalación y uso](ENTREGA_AURUM_MARKET/README.md).
- [Matriz de requisitos](ENTREGA_AURUM_MARKET/docs/MATRIZ_REQUISITOS.md).
- [Resultados del truncamiento](ENTREGA_AURUM_MARKET/docs/COMPARACION_TRUNCAMIENTO.md).

## Componentes

- `ENTREGA_AURUM_MARKET/src/aurum_market/`: ingesta, embeddings, búsqueda, métricas y reportes.
- `ENTREGA_AURUM_MARKET/scripts/`: preparación de datos, reproducción, búsqueda y truncamiento.
- `ENTREGA_AURUM_MARKET/tests/`: pruebas unitarias y de integración.
- `ENTREGA_AURUM_MARKET/resultados/`: informe y archivos de resultados.
- `ENTREGA_AURUM_MARKET/evidencias/`: hashes, métricas, persistencia y validaciones.
- `ENTREGA_AURUM_MARKET/docs/`: matriz y decisiones técnicas.

## Validación

La entrega registra 18 pruebas superadas, incluidas cuatro de integración, y un informe de siete páginas. La comparación de 64/96/192/384 tokens se ejecutó con desarrollo; conserva los CSV ciegos y la configuración de referencia. La matriz R02 documenta que el flujo no usa RAG ni un LLM para generar o reordenar resultados.

Los datos originales, las etiquetas reservadas, las cachés y los pesos no se incluyen. Las instrucciones de instalación, ejecución y pruebas están en el README de la entrega.

## Procedencia

Datos ESCI de Amazon Science; modelo `intfloat/multilingual-e5-small`; Qdrant como motor vectorial. Fuentes y licencias en [ATRIBUCION_DATOS.md](ENTREGA_AURUM_MARKET/ATRIBUCION_DATOS.md). Se utilizaron herramientas de IA como apoyo durante el desarrollo y la revisión del informe; las métricas provienen de ejecuciones documentadas.
