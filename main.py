import sys
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path
from backend.intermedio import emitir
from antlr4 import CommonTokenStream, FileStream
from antlr4.error.ErrorListener import ErrorListener
from gen.HospSimLexer import HospSimLexer
from gen.HospSimParser import HospSimParser
from semantic.semantic_visitor import SemanticVisitor
from backend.modelo import ConstructorModelo
from backend.simulador import simular, reporte
from backend.llvm_gen import GeneradorLLVM

RAIZ = Path(__file__).resolve().parent


class ColectorErrores(ErrorListener):
    def __init__(self, tipo: str):
        self.tipo = tipo
        self.errores: list[str] = []

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.errores.append(f"[Error {self.tipo}, línea {line}:{column}] {msg}")


def mostrar_tokens(lexer) -> None:
    for tok in lexer.getAllTokens():
        print(f"{tok.line}:{tok.column:<4} {HospSimLexer.symbolicNames[tok.type]:<10} '{tok.text}'")


def ejecutar_nativo(codigo_ll: str, exe: str | None) -> int:
    """Compila IR + runtime con clang y ejecuta el binario (queda en 'exe' si se indicó)."""
    try:
        return _compilar_y_ejecutar(codigo_ll, exe)
    except OSError as e:
        print(f'No se pudo compilar o ejecutar el binario nativo: {e}', file=sys.stderr)
        return 2


def _compilar_y_ejecutar(codigo_ll: str, exe: str | None) -> int:
    with tempfile.TemporaryDirectory() as carpeta:
        ll = Path(carpeta) / 'programa.ll'
        ll.write_text(codigo_ll, encoding='utf-8')
        destino = str(Path(exe).resolve()) if exe else str(Path(carpeta) / 'programa')
        # -ffp-contract=off: sin FMA, para que los double coincidan bit a bit con Python.
        cc = subprocess.run(['clang', '-O1', '-w', '-ffp-contract=off', str(ll),
                             str(RAIZ / 'runtime' / 'hospsim_rt.c'), '-o', destino],
                            capture_output=True, text=True)
        if cc.returncode != 0:
            print('Falló la compilación con clang:', cc.stderr, file=sys.stderr)
            return 2
        sys.stdout.flush()
        return subprocess.run([destino]).returncode


def main() -> int:
    cli = argparse.ArgumentParser(description='Compilador y simulador HospSim')
    cli.add_argument('archivo', help='Programa fuente .txt')
    modos = cli.add_mutually_exclusive_group()
    modos.add_argument('--tokens', action='store_true', help='Mostrar solo tokens')
    modos.add_argument('--ir', action='store_true', help='Mostrar solo código intermedio')
    modos.add_argument('--llvm', action='store_true', help='Mostrar solo el LLVM IR')
    modos.add_argument('--nativo', action='store_true', help='Compilar con clang y ejecutar el binario')
    cli.add_argument('--guardar-ll', metavar='ARCHIVO', help='Guardar el LLVM IR (.ll)')
    cli.add_argument('--exe', metavar='ARCHIVO', help='Dejar el ejecutable nativo (implica --nativo)')
    cli.add_argument('--guardar-ir', metavar='ARCHIVO', help='Guardar el código intermedio')
    opciones = cli.parse_args()
    solo_tokens = opciones.tokens
    if solo_tokens and opciones.guardar_ir:
        cli.error('--tokens no se puede combinar con --guardar-ir')
    if opciones.exe and (solo_tokens or opciones.ir or opciones.llvm):
        cli.error('--exe solo se combina con --nativo')
    if (solo_tokens or opciones.ir) and opciones.guardar_ll:
        cli.error('--guardar-ll no se puede combinar con --tokens ni --ir')
    nativo = opciones.nativo or bool(opciones.exe)
    if nativo and not shutil.which('clang'):
        print('clang no está en el PATH: --nativo/--exe necesitan clang para compilar el IR.')
        return 2
    args = [opciones.archivo]

    # 1. Análisis léxico y sintáctico
    try:
        entrada = FileStream(args[0], encoding='utf-8')
    except OSError as e:
        print(f"No se pudo leer '{args[0]}': {e.strerror}")
        return 2
    lexer = HospSimLexer(entrada)
    err_lex = ColectorErrores('Léxico')
    lexer.removeErrorListeners()
    lexer.addErrorListener(err_lex)
    if solo_tokens:
        mostrar_tokens(lexer)
        for e in err_lex.errores:
            print(' ', e)
        return 1 if err_lex.errores else 0

    parser = HospSimParser(CommonTokenStream(lexer))
    err_sin = ColectorErrores('Sintáctico')
    parser.removeErrorListeners()
    parser.addErrorListener(err_sin)
    tree = parser.program()

    if err_lex.errores or err_sin.errores:
        print('=== ERRORES LÉXICOS / SINTÁCTICOS ===')
        for e in err_lex.errores + err_sin.errores:
            print(' ', e)
        return 1

    # 2. Análisis semántico
    semantico = SemanticVisitor()
    semantico.visit(tree)

    if semantico.errors:
        print('=== ERRORES SEMÁNTICOS ===')
        for e in semantico.errors:
            print(' ', e)

    destino = sys.stderr if opciones.ir or opciones.llvm else sys.stdout
    warns = semantico.symtab.unused_warnings()
    if warns:
        print('=== ADVERTENCIAS ===', file=destino)
        for w in warns:
            print(' ', w, file=destino)

    if semantico.errors:
        return 1
    if destino is sys.stdout:
        print('Análisis semántico: OK')

    # 3. Representación intermedia y ejecución (back end)
    modelo = ConstructorModelo().construir(tree)
    intermedio = emitir(modelo)
    if opciones.guardar_ir:
        try:
            Path(opciones.guardar_ir).write_text(intermedio, encoding='utf-8')
        except OSError as e:
            print(f'No se pudo guardar el código intermedio: {e}', file=sys.stderr)
            return 2
    if opciones.ir:
        print(intermedio, end='')
        return 0
    if opciones.llvm or nativo or opciones.guardar_ll:
        codigo_ll = GeneradorLLVM().generar(tree)
        if opciones.guardar_ll:
            try:
                Path(opciones.guardar_ll).write_text(codigo_ll, encoding='utf-8')
            except OSError as e:
                print(f'No se pudo guardar el LLVM IR: {e}', file=sys.stderr)
                return 2
        if opciones.llvm:
            print(codigo_ll, end='')
            return 0
        if nativo:
            return ejecutar_nativo(codigo_ll, opciones.exe)
    print('=== RESULTADOS ===')
    for linea in reporte(modelo, simular(modelo)):
        print(' ', linea)
    return 0


if __name__ == '__main__':
    sys.exit(main())
