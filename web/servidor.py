#!/usr/bin/env python3
"""Servidor local del IDE de HospSim (solo biblioteca estándar)."""
import argparse, json, os, signal, subprocess, sys, tempfile, threading, time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
MODOS = {"ejecutar": [], "tokens": ["--tokens"], "ir": ["--ir"], "llvm": ["--llvm"], "nativo": ["--nativo"]}
MAX_CODIGO = 100 * 1024
MAX_CUERPO = 1024 * 1024  # el JSON escapa caracteres, así que admite más que el código
TIMEOUT = 10
TRABAJOS = threading.BoundedSemaphore(4)  # compilaciones simultáneas


def compilar(codigo, modo):
    ini = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, "programa.hsim")
        with open(ruta, "w", encoding="utf-8", newline="") as f:
            f.write(codigo)
        # Grupo de procesos propio: al vencer el plazo se matan también clang y el binario nativo.
        with TRABAJOS:
            p = subprocess.Popen([sys.executable, "main.py", *MODOS[modo], ruta], cwd=RAIZ,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 encoding="utf-8", errors="replace", start_new_session=True,
                                 env={**os.environ, "PYTHONUTF8": "1"})
            try:
                salida, errores = p.communicate(timeout=TIMEOUT)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, AttributeError):  # AttributeError: Windows
                    p.kill()
                p.communicate()
                salida, errores, rc = "", f"Tiempo de espera agotado ({TIMEOUT} s).", -1
    return {"ok": rc == 0, "salida": salida, "errores": errores, "codigo": rc,
            "ms": round((time.perf_counter() - ini) * 1000)}


def ejemplos():
    rutas = sorted((RAIZ / "ejemplos").glob("*.txt")) + sorted((RAIZ / "tests").glob("*.txt"))
    return [{"nombre": r.stem, "codigo": r.read_text(encoding="utf-8")} for r in rutas]


class Manejador(SimpleHTTPRequestHandler):
    timeout = TIMEOUT  # plazo de lectura del socket
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(AQUI / "static"), **kw)

    def responder(self, estado, obj):
        cuerpo = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/ejemplos":
            return self.responder(200, ejemplos())
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/compilar":
            return self.responder(404, {"error": "No encontrado"})
        try:
            n = int(self.headers.get("Content-Length", ""))
            if not 0 < n <= MAX_CUERPO:
                raise ValueError("Tamaño de cuerpo inválido")
            datos = json.loads(self.rfile.read(n))
            codigo, modo = datos["codigo"], datos["modo"]
        except (ValueError, KeyError, TypeError):
            return self.responder(400, {"error": "Se esperaba JSON válido con 'codigo' y 'modo'"})
        if not isinstance(modo, str) or modo not in MODOS:
            return self.responder(400, {"error": f"Modo inválido; use uno de {sorted(MODOS)}"})
        try:
            tam = len(codigo.encode()) if isinstance(codigo, str) else None
        except UnicodeEncodeError:
            tam = None
        if tam is None or tam > MAX_CODIGO:
            return self.responder(400, {"error": "'codigo' debe ser texto de máximo 100 KB"})
        self.responder(200, compilar(codigo, modo))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="IDE web local de HospSim")
    ap.add_argument("--puerto", type=int, default=8000)
    puerto = ap.parse_args().puerto
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    print(f"HospSim IDE en http://127.0.0.1:{puerto}  (Ctrl+C para salir)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
