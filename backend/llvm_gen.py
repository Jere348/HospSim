"""Generación de código LLVM (llvmlite) a partir del árbol ya validado.
Las expresiones se emiten como instrucciones sobre double; main llama al runtime en C
(runtime/hospsim_rt.c) que ejecuta la simulación. El orden de declaración se respeta."""
from llvmlite import ir
from gen.HospSimParser import HospSimParser
from gen.HospSimVisitor import HospSimVisitor

try:
    import llvmlite.binding as binding
except ModuleNotFoundError as exc:
    if exc.name != 'llvmlite.binding':
        raise
    binding = None  # El IDE estático solo distribuye llvmlite.ir.

MINUTOS_POR_UNIDAD = {'minuto': 1.0, 'minutos': 1.0, 'hora': 60.0, 'horas': 60.0}


class GeneradorLLVM(HospSimVisitor):

    def __init__(self):
        self.i32 = ir.IntType(32)
        self.dbl = ir.DoubleType()
        self.i8p = ir.PointerType(ir.IntType(8))
        self.module = ir.Module(name='hospsim')

        def externa(nombre, ret, args):
            return ir.Function(self.module, ir.FunctionType(ret, args), name=nombre)

        void = ir.VoidType()
        self.hs_recurso = externa('hs_recurso', self.i32, [self.i8p, self.i32])
        self.hs_proceso = externa('hs_proceso', self.i32, [self.i8p])
        self.hs_etapa = externa('hs_etapa', void, [self.i32, self.i32, self.dbl])
        self.hs_llegada = externa('hs_llegada', void, [self.i32, self.dbl])
        self.hs_simular = externa('hs_simular', void, [self.dbl])
        self.hs_atendidos = externa('hs_mostrar_atendidos', void, [])
        self.hs_espera = externa('hs_mostrar_espera', void, [])
        self.hs_ocupacion = externa('hs_mostrar_ocupacion', void, [self.i32])

        main = ir.Function(self.module, ir.FunctionType(self.i32, []), name='main')
        self.builder = ir.IRBuilder(main.append_basic_block('entry'))

        self.recursos = {}   # nombre -> (alloca double con la capacidad, id i32)
        self.procesos = {}   # nombre -> id i32
        self.simulacion = None   # ctx de 'simular'; se emite al final
        self.consultas = []      # ctx de cada 'mostrar', en orden

    def generar(self, tree) -> str:
        self.visit(tree)
        b = self.builder
        # La simulación corre con todo el modelo ya declarado, estén donde estén en el fuente.
        b.call(self.hs_simular, [self._minutos(self.simulacion.expr(), self.simulacion.timeUnit())])
        for ctx in self.consultas:
            metrica = ctx.ID(0).getText()
            if metrica == 'ocupacion':
                b.call(self.hs_ocupacion, [self.recursos[ctx.ID(1).getText()][1]])
            elif metrica == 'espera_promedio':
                b.call(self.hs_espera, [])
            else:
                b.call(self.hs_atendidos, [])
        b.ret(ir.Constant(self.i32, 0))
        texto = str(self.module) + "\n"
        if binding is not None:
            binding.initialize_native_target()
            binding.initialize_native_asmprinter()
            binding.parse_assembly(texto).verify()
        return texto

    # --- utilidades ---

    def _cadena(self, prefijo, nombre):
        datos = bytearray(nombre.encode('utf-8') + b'\0')
        tipo = ir.ArrayType(ir.IntType(8), len(datos))
        g = ir.GlobalVariable(self.module, tipo, name=self.module.get_unique_name(f'{prefijo}.{nombre}'))
        g.global_constant = True
        g.initializer = ir.Constant(tipo, datos)
        cero = ir.Constant(self.i32, 0)
        return self.builder.gep(g, [cero, cero])

    def _minutos(self, expr, unidad):
        v = self.visit(expr)
        factor = MINUTOS_POR_UNIDAD[unidad.getText()]
        return self.builder.fmul(v, ir.Constant(self.dbl, factor)) if factor != 1.0 else v

    # --- sentencias ---

    def visitProgram(self, ctx):
        for st in ctx.statement():
            self.visit(st)

    def visitResourceDecl(self, ctx):
        nombre = ctx.ID().getText()
        b = self.builder
        valor = self.visit(ctx.expr())
        # Redondeo al entero más cercano (el semántico garantiza que ya es entero).
        cap = b.fptosi(b.fadd(valor, ir.Constant(self.dbl, 0.5)), self.i32)
        ident = b.call(self.hs_recurso, [self._cadena('r', nombre), cap])
        var = b.alloca(self.dbl, name=nombre)
        b.store(b.sitofp(cap, self.dbl), var)
        self.recursos[nombre] = (var, ident)

    def visitProcessDecl(self, ctx):
        nombre = ctx.ID().getText()
        ident = self.builder.call(self.hs_proceso, [self._cadena('p', nombre)])
        self.procesos[nombre] = ident
        for st in ctx.stageStmt():
            minutos = self._minutos(st.expr(), st.timeUnit())
            self.builder.call(self.hs_etapa, [ident, self.recursos[st.ID(1).getText()][1], minutos])

    def visitArrivalStmt(self, ctx):
        minutos = self._minutos(ctx.expr(), ctx.timeUnit())
        self.builder.call(self.hs_llegada, [self.procesos[ctx.ID().getText()], minutos])

    def visitSimulateStmt(self, ctx):
        self.simulacion = ctx

    def visitShowStmt(self, ctx):
        self.consultas.append(ctx)

    # --- expresiones ---

    def visitAddExpr(self, ctx):
        a, b = self.visit(ctx.expr()), self.visit(ctx.term())
        return self.builder.fadd(a, b) if ctx.PLUS() else self.builder.fsub(a, b)

    def visitMultExpr(self, ctx):
        a, b = self.visit(ctx.term()), self.visit(ctx.factor())
        return self.builder.fmul(a, b) if ctx.MULT() else self.builder.fdiv(a, b)

    def visitTermExpr(self, ctx):
        return self.visit(ctx.term())

    def visitFactorExpr(self, ctx):
        return self.visit(ctx.factor())

    def visitNumExpr(self, ctx):
        return ir.Constant(self.dbl, float(ctx.NUMBER().getText()))

    def visitIdExpr(self, ctx):
        return self.builder.load(self.recursos[ctx.ID().getText()][0])

    def visitParenExpr(self, ctx):
        return self.visit(ctx.expr())
