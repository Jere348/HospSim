"""Compara el simulador Python con el ejecutable LLVM nativo en programas aleatorios.
Uso: python tools/comparar_backends.py [cantidad] [semilla]   (requiere clang)"""
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def programa(rnd: random.Random) -> str:
    recursos = [f'r{i}' for i in range(rnd.randint(1, 3))]
    lineas = [f'recurso {r} = {rnd.randint(1, 4)};' for r in recursos]
    procesos = [f'p{i}' for i in range(rnd.randint(1, 3))]
    for p in procesos:
        lineas.append(f'proceso {p} {{')
        for j in range(rnd.randint(1, 3)):
            lineas.append(f'  etapa e{j} usa {rnd.choice(recursos)} durante {rnd.randint(1, 40)} minutos;')
        lineas.append('}')
    for p in procesos:
        lineas.append(f'generar pacientes cada {rnd.randint(2, 30)} minutos hacia {p};')
    lineas.append(rnd.choice(['simular durante 2 horas;', f'simular durante {rnd.randint(30, 300)} minutos;']))
    lineas += ['mostrar pacientes_atendidos;', 'mostrar espera_promedio;']
    lineas += [f'mostrar ocupacion({r});' for r in recursos]
    return '\n'.join(lineas) + '\n'


def correr(fuente: Path, *flags) -> tuple[str, int]:
    r = subprocess.run([sys.executable, str(ROOT / 'main.py'), *flags, str(fuente)],
                       capture_output=True, text=True, encoding='utf-8',
                       env={**os.environ, 'PYTHONUTF8': '1'})
    return r.stdout, r.returncode


def main() -> int:
    cantidad = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    if cantidad < 1:
        sys.exit('La cantidad debe ser mayor a 0')
    rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 2026)
    diferencias = 0
    with tempfile.TemporaryDirectory() as carpeta:
        fuente = Path(carpeta) / 'aleatorio.txt'
        for i in range(cantidad):
            fuente.write_text(programa(rnd), encoding='utf-8')
            (py, rc_py), (nativo, rc_nat) = correr(fuente), correr(fuente, '--nativo')
            if py != nativo or rc_py or rc_nat or 'RESULTADOS' not in py:
                diferencias += 1
                print(f'DIFERENCIA en el programa {i}:\n{fuente.read_text()}\n--- python\n{py}--- nativo\n{nativo}')
    print(f'{cantidad} programas aleatorios comparados; {diferencias} diferencia(s).')
    return int(diferencias != 0)


if __name__ == '__main__':
    sys.exit(main())
