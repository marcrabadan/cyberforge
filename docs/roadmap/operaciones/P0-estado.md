# P0 · Estado del ejercicio y reproducción

**Responsables propuestos** · Motor de simulación, API y datos. Base de los apartados 5 y 14. [Matriz](README.md).

Ya hay revisiones de inventario, cambios controlados y un núcleo temporal con semilla, causalidad, puntos de control y reproducción. Los ejercicios de la web conservan su propio estado en memoria. Un intento de la web no modifica el historial del proyecto.

## Entregas pendientes

1. Vincular cada sesión persistente al tenant, proyecto, participante, revisión de inventario, versión de escenario y semilla. Definir qué información puede ver cada participante y rechazar la revisión obsoleta antes de escribir.
2. Unificar los efectos sobre configuración, servicio, dependencias, métricas y registros. Distinguir valores desconocidos, hechos importados y consecuencias modeladas. Registrar para cada evento el instante, la acción causante y la evidencia.
3. Ampliar el núcleo temporal con reintentos, cancelación y cambios programados, incluyendo operaciones interrumpidas. Proteger los efectos contra repeticiones de una misma solicitud. Mantener el modo web efímero independiente.
4. Exponer restauración, bifurcación y comparación en el flujo normal de un ejercicio. Guardar la razón de cada decisión y los cambios pendientes cuando falten datos.

## Prueba de cierre

Crear un caso con aplicación, PostgreSQL y firewall. Bloquear el flujo declarado durante un intervalo. Deben aparecer, en orden causal, conexiones fallidas, esperas, agotamiento del pool, errores de servicio y alerta. Restaurar el flujo y comprobar que la cola se vacía antes de declarar recuperación.

Repetir desde un punto de control y tras reiniciar el proceso. Exigir el mismo registro canónico para la misma semilla y las mismas decisiones, una única aplicación de cada cambio y rechazo de sesiones ajenas. Probar también el límite de eventos, la revisión incompatible y una dependencia desconocida. Un intento interrumpido conserva el estado incompleto.
