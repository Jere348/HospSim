; ModuleID = "hospsim"
target triple = "unknown-unknown-unknown"
target datalayout = ""

declare i32 @"hs_recurso"(i8* %".1", i32 %".2")

declare i32 @"hs_proceso"(i8* %".1")

declare void @"hs_etapa"(i32 %".1", i32 %".2", double %".3")

declare void @"hs_llegada"(i32 %".1", double %".2")

declare void @"hs_simular"(double %".1")

declare void @"hs_mostrar_atendidos"()

declare void @"hs_mostrar_espera"()

declare void @"hs_mostrar_ocupacion"(i32 %".1")

define i32 @"main"()
{
entry:
  %".2" = fadd double 0x3ff0000000000000, 0x3fe0000000000000
  %".3" = fptosi double %".2" to i32
  %".4" = getelementptr [8 x i8], [8 x i8]* @"r.medicos", i32 0, i32 0
  %".5" = call i32 @"hs_recurso"(i8* %".4", i32 %".3")
  %"medicos" = alloca double
  %".6" = sitofp i32 %".3" to double
  store double %".6", double* %"medicos"
  %".8" = getelementptr [9 x i8], [9 x i8]* @"p.atencion", i32 0, i32 0
  %".9" = call i32 @"hs_proceso"(i8* %".8")
  call void @"hs_etapa"(i32 %".9", i32 %".5", double 0x402e000000000000)
  call void @"hs_llegada"(i32 %".9", double 0x4014000000000000)
  %".12" = fmul double 0x3ff0000000000000, 0x404e000000000000
  call void @"hs_simular"(double %".12")
  call void @"hs_mostrar_atendidos"()
  call void @"hs_mostrar_espera"()
  call void @"hs_mostrar_ocupacion"(i32 %".5")
  ret i32 0
}

@"r.medicos" = constant [8 x i8] c"medicos\00"
@"p.atencion" = constant [9 x i8] c"atencion\00"
