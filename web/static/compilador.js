"use strict";

const PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
const MODOS = {ejecutar: "", tokens: "--tokens", ir: "--ir", llvm: "--llvm"};
let pyodide, compilar;

async function leerArchivo(ruta) {
  const res = await fetch(`compilador/${ruta}`);
  if (!res.ok) throw new Error(`No se pudo cargar ${ruta} (HTTP ${res.status})`);
  return res;
}

async function iniciar() {
  importScripts(`${PYODIDE_URL}pyodide.js`);
  pyodide = await loadPyodide({indexURL: PYODIDE_URL});
  await pyodide.loadPackage("micropip");
  await pyodide.runPythonAsync('import micropip; await micropip.install("antlr4-python3-runtime==4.13.1")');

  const archivos = await (await leerArchivo("archivos.json")).json();
  await Promise.all(archivos.map(async (ruta) => {
    const datos = await (await leerArchivo(ruta)).arrayBuffer();
    const destino = `/hospsim/${ruta}`;
    pyodide.FS.mkdirTree(destino.slice(0, destino.lastIndexOf("/")));
    pyodide.FS.writeFile(destino, new Uint8Array(datos));
  }));

  pyodide.runPython(`
import io
import json
import runpy
import sys
import traceback
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, "/hospsim")

def compilar(opcion):
    programa = "/tmp/programa.hsim"
    argv = sys.argv
    salida, errores = io.StringIO(), io.StringIO()
    codigo = 0
    try:
        sys.argv = ["/hospsim/main.py", *([opcion] if opcion else []), programa]
        with redirect_stdout(salida), redirect_stderr(errores):
            try:
                runpy.run_path(sys.argv[0], run_name="__main__")
            except SystemExit as exc:
                codigo = exc.code or 0
            except Exception:
                traceback.print_exc()
                codigo = 1
    finally:
        sys.argv = argv
    return json.dumps({"ok": codigo == 0, "salida": salida.getvalue(),
                       "errores": errores.getvalue(), "codigo": codigo})
  `);
  compilar = pyodide.globals.get("compilar");
}

self.onmessage = async ({data: {codigo, modo}}) => {
  try {
    if (!compilar) {
      await iniciar();
      self.postMessage({listo: true});
    }
    const inicio = performance.now();
    pyodide.FS.writeFile("/tmp/programa.hsim", codigo, {encoding: "utf8"});
    const resultado = JSON.parse(compilar(MODOS[modo]));
    resultado.ms = Math.round(performance.now() - inicio);
    self.postMessage({resultado});
  } catch (e) {
    self.postMessage({error: e.message});
  }
};
