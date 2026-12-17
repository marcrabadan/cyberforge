# P5 · Instructor opcional y aprendizaje adaptativo

**Responsables propuestos** · Formación, privacidad y seguridad. Depende de [P2](P2-formacion.md) y [P3](P3-web.md). Apartado 20.

El mentor anterior figura como obsoleto en `cyberforge/retired.py`. Mantener esa decisión hasta que una revisión de arquitectura autorice una integración nueva. El cálculo del estado y la nota debe funcionar siempre sin proveedor de IA.

1. Preparar explicaciones revisadas por especialistas para los eventos Windows, Oracle, Linux y red de [P1](P1-operaciones.md). Asociar cada pista a evidencias visibles y empezar con preguntas de investigación.
2. Hacer que la ayuda sea opcional. Separar entrenamiento de examen y bloquear la solución durante la evaluación. Registrar qué ayuda se solicitó y cuándo.
3. Proponer hipótesis alternativas, detectar contradicciones y recomendar ejercicios según errores recurrentes. Someter los escenarios generados a revisión humana y a pruebas deterministas antes de incorporarlos.
4. Separar permisos y contextos por tenant y sesión. Excluir registros locales, secretos y archivos importados del contexto del modelo. Tratar el contenido de registros como datos sin autoridad para cambiar el ejercicio.

## Prueba de cierre

Repetir un caso sin IA, con proveedor disponible y con tiempo de espera agotado. Las mismas decisiones deben producir idéntico estado y puntuación. Introducir texto engañoso en una muestra sintética y demostrar que no modifica las reglas ni revela la solución. Un instructor y un responsable de privacidad deben validar las pistas, la ausencia de filtraciones y la utilidad de la recomendación.
