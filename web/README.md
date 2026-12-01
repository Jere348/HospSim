# HospSim IDE (web local)

IDE en el navegador para probar el compilador HospSim. Solo biblioteca estándar; funciona sin conexión.

    python3 web/servidor.py --puerto 8000     # luego abrir http://127.0.0.1:8000

- **Ejecutar** (Ctrl+Enter): compila y simula; muestra métricas y barras de ocupación en Consola.
- **Tokens**: `--tokens`, análisis léxico. **Código intermedio**: `--ir`. **LLVM IR**: `--llvm`.
- **Nativo (clang)**: `--nativo`, compila con clang y ejecuta (requiere clang).
- **Limpiar** vacía el editor; **Descargar .txt** guarda el programa; el selector carga `ejemplos/` y `tests/`.
- Los errores con "línea N" resaltan esa línea y son clicables. El código se guarda en localStorage.
- API: `POST /api/compilar {codigo, modo}` y `GET /api/ejemplos`; escucha solo en 127.0.0.1, timeout 10 s.
