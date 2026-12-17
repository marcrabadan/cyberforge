# P1 · Operaciones interactivas

**Responsables propuestos** · Redes, sistemas, DBA y seguridad. Depende de [P0](P0-estado.md). Cubre los apartados 5–10 y 15.

| Área | Trabajo pendiente | Prueba de aceptación |
|---|---|---|
| Topología y terminal | Conectar editor, subredes, interfaces, configuración, dependencias y flujos al mismo estado. Ampliar los comandos por dispositivo con gramática y errores documentados. | Mover un puerto de VLAN modifica la ruta y los eventos. Una instrucción desconocida no cambia el modelo ni ejecuta procesos externos. |
| Redes | Ampliar hacia IPv6, tablas MAC y vecinos, trunks, STP, LACP, routing dinámico, NAT, ACL, MTU, QoS, VPN, Wi-Fi y segmentación. Modelar conflictos, pérdidas y latencia. | Una ruta asimétrica no valida un flujo de ida y vuelta. Probar conectividad autorizada, denegación de invitados y resultado desconocido cuando falte configuración. |
| Servicios y protección | Añadir DNSSEC, DHCP, tiempo, directorio, AAA, proxies, TLS, nftables, Windows Firewall y políticas de acceso. | Una corrección DNS no subsana una ACL incorrecta. Verificar caducidad de certificados y agotamiento DHCP de forma independiente. |
| Vulnerabilidades | Relacionar CVE aplicable, versión activa, SBOM, CVSS, EPSS, KEV, exposición, excepciones y mitigaciones con el plan de cambio. | Mantener candidatos sin confirmar cuando falte contexto. Comprobar un falso positivo y la reapertura del riesgo después de revertir. |
| Parches | Extender el ejemplo de dos servidores a sistema operativo, kernel, runtimes, dependencias, imágenes, Kubernetes, firmware, hipervisores y almacenamiento. Incluir ventana, piloto, incompatibilidad, copia restaurable y observación posterior. | Demostrar una actualización gradual sin interrupción y otra fallida con reversión. Un paquete instalado que todavía no está activo no cierra el hallazgo. |
| Windows y Linux | Ampliar cuentas, AD, GPO, permisos, servicios, tareas, actualizaciones, hardening, systemd, journald, disco, inodos, memoria, arranque y controles obligatorios. | Un usuario vuelve a bloquearse si quedan credenciales obsoletas. Un servicio con pocos inodos sigue fallando aunque haya bytes libres. |
| Bases de datos | Añadir sesiones, bloqueos, transacciones, planes SQL, privilegios, auditoría, copias, migraciones y restauración en Oracle y PostgreSQL. Incorporar después motores SQL adicionales, documentos, cachés e índices. | Distinguir listener no disponible, cuenta bloqueada y límite de procesos. Exigir reconciliación de operaciones antes del cierre. |
| Registros | Ampliar orígenes Windows, Linux, Oracle, red, Kubernetes, aplicaciones, cloud y SIEM. Añadir filtros temporales, agrupación, gráficos, evidencias, correlación y subconjuntos documentados de consultas. | Comparar relojes desalineados, duplicados y eventos ausentes. Producir una cronología y una hipótesis refutable. Un 4625 aislado no demuestra un incidente. |

## Catálogos de referencia pendientes

- Windows · Completar proveedor, campos y explicaciones para 4624, 4625, 4634, 4648, 4672, 4688, 4720, 4726, 4728, 4740, 4768, 4769, 4776, 1102, 7045 y 6008.
- Oracle · Documentar contexto y diagnóstico diferencial de ORA-00020, 00054, 00060, 01017, 01031, 01555, 01653, 04031, 12154, 12514, 12516, 12541 y 28000.
- Consultas · Definir límites de tiempo y tamaño para expresiones regulares, grep, awk, journalctl, Get-WinEvent, SQL, LogQL, Kusto, Kibana y SPL. Evaluar solo sobre datos simulados y muestras autorizadas.
