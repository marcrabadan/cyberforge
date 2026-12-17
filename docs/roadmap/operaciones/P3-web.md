# P3 · Web, importaciones y privacidad

**Responsables propuestos** · Frontend, privacidad y accesibilidad. La demostración web es autónoma. La conexión con ejercicios persistentes requiere [P0](P0-estado.md) y [P2](P2-formacion.md). Apartados 18, 19, 22 y 26.

## Límites que debe conocer el usuario

| Recorrido disponible | Trabajo pendiente |
|---|---|
| Interactive Labs · Cinco casos por perfil, terminal de lectura simulada, cambios predefinidos, verificación, comparación breve, JSON e impresión | Variantes de cada caso en los cuatro niveles, pistas progresivas, comparación de decisiones y accesibilidad manual de gráficos y PDF. La terminal no es un shell. |
| Infrastructure · Fallos combinables y réplica en la maqueta de pedidos | Edición visual de cualquier topología importada y previsualización de configuraciones sin alterar el original. |
| Survive the Chaos · CSV local de dependencias obligatorias, hasta 50 activos y 200 filas, 64 KiB | Diagnóstico de relaciones desconocidas, grupos de redundancia, ciclos y edición segura. Generar ejercicios de parches y vulnerabilidades desde el inventario. |
| Visor local · Texto UTF-8 .log y .txt de hasta 256 KiB con búsqueda literal y primeros 200 resultados | CSV, JSON, JSONL, Syslog estructurado, EVTX y exportaciones de observabilidad. Normalizar zonas horarias, marcar eventos, detectar duplicados y construir un caso desde una selección. |

## Entregas pendientes y aceptación

1. Incorporar previsualización local de JSON, YAML, planes Terraform, manifiestos Kubernetes, valores Helm, Compose, inventarios Ansible, CMDB y diagramas. Reutilizar las reglas de metadatos compatibles de `cyberforge/iac.py` sin enviar el archivo al servidor. Ante relaciones ambiguas, pedir corrección y conservar el estado desconocido.
2. Reforzar la ocultación de secretos multilínea, valores codificados e identificadores personales. El filtro actual oculta líneas con marcadores habituales y puede fallar. Solo deben usarse muestras anonimizadas. Mantener el contenido fuera de URLs, telemetría, almacenamiento, informes de terceros e IA.
3. Ampliar las pruebas de archivos vacíos, inválidos, grandes y con texto que parezca HTML. Interrumpir una lectura, borrar, recargar y navegar atrás. Comprobar tráfico, cachés, IndexedDB y almacenamiento en cada navegador admitido. Verificar que la descarga explícita de un informe no contiene el archivo local.
4. Validar enlaces públicos de Pages tras el despliegue autorizado. Recorrer portada, cinco casos y visor con teclado, lector de pantalla, zoom y pantallas táctiles. Probar Chrome, Firefox y Safari. Adjuntar las observaciones y tiempos de respuesta medidos.

La promesa de procesamiento local pertenece al visor y al simulador CSV. La consola guarda los proyectos y sus evidencias. La práctica guiada anterior y el test de conocimientos usan almacenamiento de sesión independiente.
