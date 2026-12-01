#!/usr/bin/env python3
"""Prepara el sitio estático de HospSim en _site/."""

import json
import shutil
import sys
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from web.servidor import ejemplos


def copiar_ir(destino):
    try:
        llvmlite = distribution("llvmlite")
    except PackageNotFoundError:
        raise SystemExit("Instala llvmlite primero con python3 -m pip install -r requirements.txt") from None

    destino.mkdir(parents=True)
    # llvmlite.ir.types usa esta opción del paquete padre. El valor coincide con el predeterminado.
    (destino / "__init__.py").write_text("ir_layer_typed_pointers_enabled = True\n", encoding="utf-8")
    for archivo in llvmlite.files:
        if archivo.parts[:2] == ("llvmlite", "ir") and archivo.suffix == ".py":
            ruta = destino / archivo.relative_to("llvmlite")
            ruta.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(llvmlite.locate_file(archivo), ruta)
    licencia = next(archivo for archivo in llvmlite.files if archivo.name == "LICENSE")
    shutil.copyfile(llvmlite.locate_file(licencia), destino / "LICENSE")


def construir(sitio):
    shutil.copytree(RAIZ / "web" / "static", sitio)
    (sitio / "ejemplos.json").write_text(json.dumps(ejemplos(), ensure_ascii=False), encoding="utf-8")

    compilador = sitio / "compilador"
    compilador.mkdir()
    shutil.copyfile(RAIZ / "main.py", compilador / "main.py")
    for paquete in ("gen", "semantic", "backend"):
        for origen in (RAIZ / paquete).rglob("*.py"):
            destino = compilador / origen.relative_to(RAIZ)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen, destino)
    copiar_ir(compilador / "llvmlite")
    archivos = sorted(ruta.relative_to(compilador).as_posix() for ruta in compilador.rglob("*.py"))
    (compilador / "archivos.json").write_text(json.dumps(archivos), encoding="utf-8")


def main():
    destino = RAIZ / "_site"
    with TemporaryDirectory(dir=RAIZ) as tmp:
        sitio = Path(tmp) / "site"
        construir(sitio)
        if destino.exists():
            shutil.rmtree(destino)
        sitio.rename(destino)
    print(f"Sitio listo en {destino}")


if __name__ == "__main__":
    main()
