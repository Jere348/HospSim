# Guion del video de demostración – Hito 3 (máx. 5 minutos)

Grabar la pantalla con la terminal en la carpeta del repositorio y, en la segunda mitad, el IDE web
(`python web/servidor.py`, abrir http://127.0.0.1:8000).

| Tiempo | Qué se dice | Qué se muestra |
|---|---|---|
| 0:00 – 0:25 | Grupo y problema: decidir capacidad (médicos, camas) sin herramientas accesibles de simulación. | Diapositivas 1–2. |
| 0:25 – 0:50 | Qué es HospSim: recursos, procesos con etapas, llegadas, simulación y métricas. | `ejemplos/atencion.txt` en el IDE. |
| 0:50 – 1:20 | Fase léxica y sintáctica: tokens, gramática E/T/F, un error sintáctico. | Botón **Tokens**; `tests/error_sintactico.txt` desde el selector. |
| 1:20 – 2:00 | Fase semántica: tabla de símbolos y errores; clic en el error para ir a la línea. | `tests/error_tipos.txt` y `tests/error_tiempos.txt` en el IDE. |
| 2:00 – 2:30 | Código intermedio y Modelo. | Botón **Código intermedio**. |
| 2:30 – 3:30 | Generación de código LLVM: fadd/fmul sobre double, llamadas al runtime, verificación del IR; compilación con clang. | Botón **LLVM IR**; luego **Nativo (clang)**; en terminal `python main.py --exe consultorio ejemplos/atencion.txt` y `./consultorio`. |
| 3:30 – 4:00 | Explicar a mano un resultado (4 atendidos, espera 15, ocupación 100 %). | Tarjetas y barra de ocupación del IDE. |
| 4:00 – 4:40 | Validación: pruebas automáticas, 200 programas aleatorios sin diferencias, rendimiento ≈18×. | `python run_tests.py` y `python tools/comparar_backends.py 50`. |
| 4:40 – 5:00 | Conclusiones y límites. | Diapositiva 15. |
