# CyberForge · Laboratorios de operaciones

Revisión de la especificación de formación del 17 de diciembre de 2026. La base anterior a estos casos es `40bcca0`. Estas fases agrupan el trabajo formativo pendiente. Conservan los incrementos de [arquitectura](../IMPLEMENTATION_ROADMAP.md), las decisiones de [migración](../MIGRATION_STRATEGY.md) y las condiciones independientes de [aceptación de 1.0](../../release-acceptance.md).

**Cómo leer la matriz.** Complete identifica exclusivamente un recorrido delimitado que cuenta con una prueba ejecutada. Partial cubre solo parte de la necesidad. Missing señala una capacidad pendiente. Untested exige evidencia adicional. UI Only y Broken se reservan para controles sin comportamiento y defectos reproducibles. Que un escenario tenga un título similar al de la especificación no prueba equivalencia.

## Cobertura y evidencias

Las rutas de código y pruebas parten de la raíz del repositorio. La columna de fase enlaza con las tareas, dependencias y condiciones de cierre.

| Secciones | Alcance y estado | Evidencia y límite | Fase |
|---|---|---|---|
| 5, 14 | Partial · Modelo y propagación | `cyberforge/model/`, `designer.py`, `core.py`, `temporal/kernel.py` dentro de `cyberforge/`. `tests/test_inc1_temporal.py` verifica semillas, reanudación, fallos y firmware. Los casos estáticos tienen estado propio. | [P0](P0-estado.md) |
| 6 | Partial · CVE y mantenimiento | `cyberforge/intelligence.py`, `sbom.py`, `tests/test_vulnerability.py`, `tests/test_inc1_software.py`. Se distingue software instalado y en ejecución. La actualización por pares en la web usa una referencia ficticia. | [P1](P1-operaciones.md) |
| 7 | Partial · Redes | `cyberforge/twin/engines/l2.py` y `l3.py`, `tests/test_p31_network_and_simulation.py`. Alcance VLAN y veredictos de flujo acotados. El caso web representa cinco cambios concretos. | [P1](P1-operaciones.md) |
| 8–10, 15 | Partial · Sistemas, bases de datos, terminal y registros | `cyberforge/investigation.py` y `tests/test_evidence_import.py` cubren eventos de proyecto. `website/operations.js` modela tareas Windows, un gateway Linux, PostgreSQL y un incidente Oracle. Solo admite las lecturas enumeradas en cada caso. | [P1](P1-operaciones.md) |
| 3, 4, 16, 17, 21 | Partial · Perfiles y evaluación | `cyberforge/learning.py`, `lab_quality.py`, `tests/test_training.py`, `website/assessments.js` y `labs.js`. Cinco casos nuevos, un nivel por caso. Los perfiles filtran el catálogo. Las notas no se califican automáticamente. | [P2](P2-formacion.md) |
| 18, 22, 26 | Complete · Cinco recorridos de ejemplo delimitados | `website/index.html`, `labs.html`, `labs.js`, `operations.js`. `scripts/test_operations.js` prueba los resultados y las alternativas. `scripts/build_product_site.py` recorre los cinco casos. `scripts/browser_e2e.py` comprueba la entrada desde Exercises. | [P3](P3-web.md) |
| 19 | Partial · Importación | `website/chaos.js` y `labs.js` procesan CSV de relaciones y texto en memoria. `cyberforge/iac.py` y `tests/test_iac_examples.py` cubren subconjuntos de metadatos de proyecto. Los registros de proyecto sí se guardan. | [P3](P3-web.md) |
| 11–13 | Partial · Sistemas distribuidos y recuperación | `cyberforge/incidents.py`, `recovery_runtime.py`, `tests/test_controller_lifecycle.py`, `tests/test_recovery_runtime.py` y `website/operations.js`. La crisis tiene nueve decisiones predeterminadas. Los Jobs aislados son sintéticos. | [P4](P4-resiliencia.md) |
| 20 | Missing · Instructor adaptativo de la especificación | `cyberforge/retired.py` marca el mentor anterior como obsoleto. `tests/test_ai_providers.py` comprueba proveedores, sin validar pedagogía ni evaluación. | [P5](P5-instructor.md) |
| 23–25 | Untested · Validación independiente del producto ampliado | `.github/workflows/ci.yml` y `pages.yml`, `Dockerfile`, `helm/cyberforge/`, `scripts/verify_database.sh` y `scripts/verify_image.sh`. Los resultados de CI cubren entornos desechables. Faltan accesibilidad manual, revisión docente, carga representativa y el segundo operador en destino. | [Aceptación](../../release-acceptance.md) |

## Comprobación reproducible

Desde la raíz, con las dependencias de desarrollo instaladas, ejecutar los mismos casos que se usan para la revisión.

```sh
node scripts/test_operations.js
python -m unittest discover -s tests
python -m pip install playwright==1.51.0
python -m playwright install chromium
python scripts/build_product_site.py
python -m http.server 8080 --bind 127.0.0.1 --directory website
```

Abrir [Interactive Labs](http://127.0.0.1:8080/labs.html). Elegir un perfil, completar las lecturas y los cambios, verificar y exportar JSON. Terminar otro intento con **End & show solution** debe producir **Incomplete**. Revisar la sección [web](../../product-website.md) para conocer los límites del visor y los comandos.

Para cerrar cada fase, adjuntar SHA, entorno, entradas sintéticas, prueba ejecutada, resultado observado y responsable de revisión. Registrar por separado la evidencia de despliegue y recuperación. El objetivo completo es recorrer los veinte pasos del apartado 25 con un proyecto aislado y repetirlos con otro operador.
