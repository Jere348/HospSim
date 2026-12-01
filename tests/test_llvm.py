"""Pruebas del back end LLVM: IR válido, salida nativa idéntica y expresiones sin plegar."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from llvmlite import binding

ROOT = Path(__file__).resolve().parents[1]
ENTORNO = {**os.environ, 'PYTHONUTF8': '1'}
CASOS = [c for c in sorted((ROOT / 'tests').glob('*.txt'))
         if '=== ERRORES' not in (ROOT / 'tests/esperado' / (c.stem + '.out')).read_text(encoding='utf-8')]


def main_py(*args):
    return subprocess.run([sys.executable, str(ROOT / 'main.py'), *args], capture_output=True,
                          text=True, encoding='utf-8', env=ENTORNO)


class PruebasLLVM(unittest.TestCase):
    def test_ir_verifica(self):
        binding.initialize_native_target()
        for caso in CASOS:
            with self.subTest(caso=caso.stem):
                r = main_py('--llvm', str(caso))
                self.assertEqual(r.returncode, 0, r.stderr)
                binding.parse_assembly(r.stdout).verify()

    @unittest.skipUnless(shutil.which('clang'), 'requiere clang')
    def test_nativo_igual_al_esperado(self):
        for caso in CASOS:
            with self.subTest(caso=caso.stem):
                esperado = (ROOT / 'tests/esperado' / (caso.stem + '.out')).read_text(encoding='utf-8')
                r = main_py('--nativo', str(caso))
                self.assertEqual(r.stdout + r.stderr, esperado)
                self.assertEqual(r.returncode, 0)

    def test_expresion_no_se_pliega(self):
        with tempfile.TemporaryDirectory() as carpeta:
            fuente = Path(carpeta) / 'e.txt'
            fuente.write_text('recurso m = 2 * 1;\nproceso p { etapa e usa m durante 1 hora; }\n'
                              'generar pacientes cada 5 minutos hacia p;\nsimular durante 1 hora;\n',
                              encoding='utf-8')
            ir = main_py('--llvm', str(fuente)).stdout
        self.assertIn('fmul double 0x4000000000000000, 0x3ff0000000000000', ir)  # 2.0 * 1.0
        self.assertIn('fmul double 0x3ff0000000000000, 0x404e000000000000', ir)  # 1 hora * 60.0


if __name__ == '__main__':
    unittest.main()
