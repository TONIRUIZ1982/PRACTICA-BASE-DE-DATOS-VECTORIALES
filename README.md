# Aurum Market · Bases de datos vectoriales

Práctica de PontIA: búsqueda semántica y control de duplicados con E5 multilingüe, Qdrant, BM25 y fusión RRF. Autor: Antonio José Ruiz Expósito.

La entrega incluye código, comandos reproducibles, pruebas, informe, matriz de 59 requisitos y evidencias de las ejecuciones. El catálogo oficial contiene 15.000 productos; las métricas etiquetadas se calculan con las ocho consultas de desarrollo y sus 248 juicios. Los resultados con los 336 productos de clase no se presentan como resultados oficiales.

## Archivos principales

- [Entrega_Aurum_Market.zip](Entrega_Aurum_Market.zip): archivo completo listo para entregar. También se incluye la carpeta `ENTREGA_AURUM_MARKET` para consultar o revisar el proyecto directamente.
- [Informe PDF](ENTREGA_AURUM_MARKET/resultados/Informe_Aurum_Market.pdf).
- [Instalación y reproducción](ENTREGA_AURUM_MARKET/README.md).
- [Matriz de requisitos](ENTREGA_AURUM_MARKET/docs/MATRIZ_REQUISITOS.md).
- [Comparación de truncamiento](ENTREGA_AURUM_MARKET/docs/COMPARACION_TRUNCAMIENTO.md): 64, 96, 192 y 384 tokens sobre desarrollo.
- [Decisiones y estabilidad](ENTREGA_AURUM_MARKET/docs/DECISIONES_Y_ESTABILIDAD.md).

## Validación

18 pruebas superadas, incluidas cuatro de integración. Informe de siete páginas, con comparación de truncamiento y comprobación adicional del coste con orden alternado. Se han recalculado independientemente 288 métricas por consulta. El ZIP se ha comprobado contra la carpeta y el manifiesto de hashes.

Se comprueban ingesta idempotente, persistencia, filtros de marca, ANN frente a coseno exacto, calidad de ranking, latencias, duplicados y replay de eventos. La ampliación del truncamiento utiliza exclusivamente desarrollo y conserva los dos CSV ciegos y la configuración de referencia, con verificación SHA-256.

Las pruebas de integración requieren Qdrant. El experimento aislado de truncamiento no lo necesita. Los comandos y sus dependencias están en el README de la entrega; el manifiesto de hashes distribuido dentro del ZIP cubre los archivos del paquete.

## Datos y alcance

Los datos originales, entornos virtuales, cachés, pesos del modelo y volúmenes de Qdrant no se distribuyen. Para reproducir, utiliza el material de alumnado y su manifiesto, según las instrucciones. La atribución de los datos y modelos figura en [ATRIBUCION_DATOS.md](ENTREGA_AURUM_MARKET/ATRIBUCION_DATOS.md).

Las predicciones ciegas quedan pendientes de la corrección externa. Las métricas de desarrollo, especialmente el ajuste de duplicados sobre 14 ejemplos, no demuestran generalización ni aseguran una calificación. En el README y el informe se explica que se utilizaron herramientas de IA como apoyo durante el desarrollo y la revisión; las cifras proceden de ejecuciones registradas.
