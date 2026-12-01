# HospSim

Lenguaje de dominio específico para simular la atención en un hospital y su compilador
(Python 3 + ANTLR4). Trabajo del curso Teoría de Compiladores (1ACC0218), UPC 2026-2.

```
recurso medicos = 1;
proceso atencion {
    etapa consulta usa medicos durante 15 minutos;
}
generar pacientes cada 5 minutos hacia atencion;
simular durante 1 hora;
mostrar pacientes_atendidos;      // = 4
mostrar espera_promedio;          // = 15.00 minutos
mostrar ocupacion(medicos);       // = 100.00 %
```

## Uso

```bash
pip install antlr4-python3-runtime==4.13.1
python3 main.py tests/entrada_completa.txt          # compila y ejecuta
python3 main.py --tokens tests/entrada_correcta.txt # solo análisis léxico
python3 tools/derivaciones.py                        # derivaciones más a la izquierda
python3 run_tests.py                                 # pruebas automáticas
make generate                                        # (opcional) regenera gen/ con ANTLR 4.13.1
```

## Generación de código LLVM

```bash
pip install -r requirements.txt                       # incluye llvmlite
python3 main.py --llvm ejemplos/atencion.txt          # solo el LLVM IR (advertencias a stderr)
python3 main.py --nativo ejemplos/atencion.txt        # IR + runtime -> clang -> ejecuta
python3 main.py --guardar-ll salida.ll ejemplos/atencion.txt
python3 main.py --exe atencion ejemplos/atencion.txt  # deja el ejecutable (implica --nativo)
```

`backend/llvm_gen.py` emite un `main` que evalúa las expresiones con `fadd/fsub/fmul/fdiv` sobre `double` y llama al runtime `runtime/hospsim_rt.c` (simulación en C99). `--nativo` y `--exe` requieren `clang` en el PATH (si falta, salen con código 2). La salida es idéntica a la del modo por defecto.

## IDE web

El [IDE web de HospSim](https://jere348.github.io/HospSim/) permite editar y cargar ejemplos, ejecutar la simulación y ver los tokens, el código intermedio y el LLVM IR. Pyodide carga el compilador en el navegador al usarlo por primera vez. El modo **Nativo (clang)** requiere el IDE local.

```bash
python3 web/servidor.py        # abrir http://127.0.0.1:8000
```

Editor con resaltado, botones para ejecutar, ver tokens, código intermedio, LLVM IR y compilar en nativo. Detalles en `web/README.md`.

## Estructura

| Ruta | Contenido |
|---|---|
| `HospSim.g4` | Gramática léxica y sintáctica (ANTLR4). |
| `gen/` | Código generado por ANTLR (incluido para no requerir Java). |
| `main.py` | Driver: léxico → sintáctico → semántico → representación intermedia → simulación. |
| `semantic/` | Tabla de símbolos por ámbitos y analizador semántico (22 verificaciones). |
| `backend/` | Representación intermedia (`modelo.py`), simulación (`simulador.py`) y generador LLVM (`llvm_gen.py`). |
| `runtime/` | Runtime en C (`hospsim_rt.c`) enlazado con el IR LLVM. |
| `web/` | IDE web y servidor local (solo biblioteca estándar para el servidor). |
| `tools/comparar_backends.py` | Compara intérprete y ejecutable nativo en programas aleatorios. |
| `tools/derivaciones.py` | Derivaciones más a la izquierda en la notación del curso, generadas desde el parser. |
| `tests/` | Programas de prueba y salidas esperadas (`tests/esperado/`). |
| `docs/` | Informe, presentación, arquitectura, plan de validación y guion del video. |

## Alcance

Incluye análisis léxico, sintáctico y semántico, representación intermedia, emisión textual, simulador por eventos discretos y generación de código LLVM (llvmlite) con un runtime en C. El simulador Python queda como intérprete de referencia. El archivo `.ir` describe el modelo; la ejecución utiliza el mismo `Modelo` interno, no un lector del archivo `.ir`.

## Equipo

- Alvaro Jerry Rivera Calderón
- Ericks Santiago Alarcon Castellanos
- Rodrigo Aaron Colonio Soto

Ciencias de la Computación · Sección 4889
Profesor: JOSE LUIS SONCCO ALVAREZ

## Inicio en Windows PowerShell

1. Extraer el ZIP completo.
2. Abrir la carpeta `HospSim` en VS Code y abrir una terminal PowerShell.
3. Ejecutar:

```powershell
python -m pip install -r requirements.txt
python main.py ejemplos/atencion.txt
python main.py --ir ejemplos/atencion.txt
python main.py --ir --guardar-ir salida.ir ejemplos/atencion.txt
python run_tests.py
```

El primer ejemplo produce 4 pacientes atendidos, espera promedio 15.00 minutos y ocupación 100.00 %. El último comando comprueba 20 casos originales, 11 regresiones y 3 pruebas LLVM (estas requieren clang para la parte nativa). Se requiere Python 3.10 o posterior. No hace falta VirtualBox ni Java para ejecutar; `gen/` ya contiene los archivos ANTLR generados.

## Reglas de simulación

Cada recurso mantiene una cola FIFO común a los procesos que lo usan. Se procesan eventos cronológicamente. A igual tiempo, las finalizaciones preceden a las llegadas; después desempata el orden de inserción. Los que ya esperan conservan prioridad. Se generan llegadas antes del horizonte, y se incluyen finalizaciones exactamente en él. La espera promedio considera solo pacientes que terminan; la ocupación incluye trabajo parcial dentro del horizonte.
