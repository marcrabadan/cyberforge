# P4 · Servicios distribuidos, continuidad y caos

**Responsables propuestos** · SRE, plataforma, DBA y arquitectura. Requiere [P0](P0-estado.md), [P1](P1-operaciones.md) y métricas de [P2](P2-formacion.md). Apartados 11–14.

La web reproduce una degradación distribuida y una crisis de nueve hitos. Usa un reloj por decisión, importes ficticios y reglas acotadas. El despliegue existente de CyberForge en Kubernetes y sus Jobs sintéticos sirven para operar el producto. La práctica de administrar un clúster arbitrario queda pendiente.

| Entrega | Alcance pendiente | Resultado exigido |
|---|---|---|
| Cloud híbrida | AWS, Azure y GCP con redes, IAM, secretos, regiones, balanceo, almacenamiento, servicios gestionados y coste. | La pérdida de una zona conserva el servicio solo cuando el modelo mantiene capacidad suficiente y las dependencias críticas. |
| Kubernetes | Cargas, sondas, RBAC, redes, cuotas, almacenamiento, afinidad, escalado, KEDA, PDB, Helm y Argo CD. | Reproducir falta de memoria, imagen inválida, volumen lleno y pérdida de quorum. Corregir una sonda no soluciona una pérdida de datos. |
| DevSecOps | CI/CD, GitOps, IaC, SBOM, SAST, SCA, análisis de imagen, firma, políticas y cambios canary o blue-green. | Detener una revisión incompatible, restaurar la anterior y verificar que no hay pedidos duplicados. |
| Observabilidad | Correlación de logs, trazas y métricas de recursos, conexiones, colas, latencias, p50/p95/p99, SLO y presupuesto de error. | El mismo identificador permite recorrer una petición entre gateway, pod y base de datos. La ausencia de telemetría no da estado saludable. |
| Continuidad | Eventos condicionados y simultáneos, personal limitado, fallos de región, corrupción, backups defectuosos, replicación, certificados, DNS, degradación controlada y retorno al primario. | Comparar dos planes con la misma semilla. Registrar intervalos de indisponibilidad, RTO, RPO, pérdidas, costes y estado de cada escritura. Impedir una promoción con doble escritor. |

## Prueba de cierre

Ejecutar dos veces un caso de partición entre centros con una réplica retrasada, caída parcial de métricas y presión de dirección. Entregar un parte con incertidumbres, decidir si activar DR y demostrar la reconciliación durante el retorno. Contrastar las predicciones frente a un entorno desechable y documentar desviaciones. Medir carga y validar CNI según [aceptación](../../release-acceptance.md).
