/* Runtime de HospSim en C99: reproduce backend/simulador.py (simulación por eventos).
 * Eventos ordenados por (tiempo, prioridad fin=0 < llegada=1, secuencia de inserción).
 * Salida: hs_simular imprime "=== RESULTADOS ===" y cada hs_mostrar_* una línea con
 * dos espacios de sangría; "Análisis semántico: OK" lo imprime main.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int recurso; double duracion; } Etapa;
typedef struct { Etapa *v; int n, cap; } Etapas;
typedef struct { int proceso, indice; double espera, llegada; } Espera;
typedef struct {
    const char *nombre; int capacidad, libres; double ocupado;
    Espera *cola; int cabeza, n, cap;          /* FIFO: cabeza..n */
} Recurso;
typedef struct { int proceso; double intervalo; } Llegada;
typedef struct {
    double t; int prioridad; long seq;
    int flujo, k;                               /* llegada */
    int proceso, indice; double espera;         /* fin */
} Evento;

static Recurso *rec; static int n_rec, cap_rec;
static Etapas *proc; static int n_proc, cap_proc;
static Llegada *lleg; static int n_lleg, cap_lleg;
static Evento *heap; static int n_heap, cap_heap;
static long secuencia;
static int atendidos; static double espera_total, T;

static void *crece(void *p, int n, int *cap, size_t tam) {
    if (n == *cap) {
        *cap = *cap ? *cap * 2 : 8;
        p = realloc(p, (size_t)*cap * tam);
        if (!p) { fputs("sin memoria\n", stderr); exit(2); }
    }
    return p;
}

int hs_recurso(const char *nombre, int capacidad) {
    rec = crece(rec, n_rec, &cap_rec, sizeof *rec);
    Recurso r = {0};
    r.nombre = nombre;  /* cadena global constante del IR: vive todo el programa */
    r.capacidad = r.libres = capacidad;
    rec[n_rec] = r;
    return n_rec++;
}

int hs_proceso(const char *nombre) {
    (void)nombre;
    proc = crece(proc, n_proc, &cap_proc, sizeof *proc);
    memset(&proc[n_proc], 0, sizeof *proc);
    return n_proc++;
}

void hs_etapa(int p, int r, double minutos) {
    Etapas *e = &proc[p];
    e->v = crece(e->v, e->n, &e->cap, sizeof *e->v);
    e->v[e->n].recurso = r; e->v[e->n].duracion = minutos; e->n++;
}

void hs_llegada(int p, double intervalo) {
    lleg = crece(lleg, n_lleg, &cap_lleg, sizeof *lleg);
    lleg[n_lleg].proceso = p; lleg[n_lleg].intervalo = intervalo; n_lleg++;
}

/* Heap binario: menor (t, prioridad, seq) arriba. */
static int menor(const Evento *a, const Evento *b) {
    if (a->t != b->t) return a->t < b->t;
    if (a->prioridad != b->prioridad) return a->prioridad < b->prioridad;
    return a->seq < b->seq;
}

static void programar(Evento e) {
    heap = crece(heap, n_heap, &cap_heap, sizeof *heap);
    e.seq = secuencia++;
    int i = n_heap++;
    while (i > 0 && menor(&e, &heap[(i - 1) / 2])) { heap[i] = heap[(i - 1) / 2]; i = (i - 1) / 2; }
    heap[i] = e;
}

static Evento sacar(void) {
    Evento top = heap[0], ult = heap[--n_heap];
    int i = 0;
    for (;;) {
        int h = 2 * i + 1;
        if (h >= n_heap) break;
        if (h + 1 < n_heap && menor(&heap[h + 1], &heap[h])) h++;
        if (!menor(&heap[h], &ult)) break;
        heap[i] = heap[h]; i = h;
    }
    if (n_heap) heap[i] = ult;
    return top;
}

static void atender(int r, double t) {
    Recurso *R = &rec[r];
    while (R->libres && R->cabeza < R->n) {
        Espera w = R->cola[R->cabeza++];
        Etapa et = proc[w.proceso].v[w.indice];
        R->libres--;
        double resto = T - t > 0.0 ? T - t : 0.0;
        R->ocupado += et.duracion < resto ? et.duracion : resto;
        Evento e = {0};
        e.t = t + et.duracion; e.prioridad = 0;
        e.proceso = w.proceso; e.indice = w.indice; e.espera = w.espera + t - w.llegada;
        programar(e);
    }
}

static void encolar(int p, int indice, double espera, double t) {
    Recurso *R = &rec[proc[p].v[indice].recurso];
    /* Reutiliza el espacio de los ya atendidos: la memoria queda acotada por la cola máxima. */
    if (R->cabeza == R->n) R->cabeza = R->n = 0;
    else if (R->n == R->cap && R->cabeza > 0) {
        memmove(R->cola, R->cola + R->cabeza, (size_t)(R->n - R->cabeza) * sizeof *R->cola);
        R->n -= R->cabeza; R->cabeza = 0;
    }
    R->cola = crece(R->cola, R->n, &R->cap, sizeof *R->cola);
    Espera w = { p, indice, espera, t };
    R->cola[R->n++] = w;
    atender(proc[p].v[indice].recurso, t);
}

void hs_simular(double T_min) {
    T = T_min;
    for (int i = 0; i < n_lleg; i++) {
        Evento e = {0};
        e.t = 0.0; e.prioridad = 1; e.flujo = i; e.k = 0;
        programar(e);
    }
    while (n_heap) {
        Evento e = sacar();
        if (e.t > T) break;
        if (e.prioridad == 1) {
            if (e.t >= T) continue;
            Llegada *l = &lleg[e.flujo];
            encolar(l->proceso, 0, 0.0, e.t);
            double sig = (e.k + 1) * l->intervalo;
            if (sig < T) {
                Evento s = {0};
                s.t = sig; s.prioridad = 1; s.flujo = e.flujo; s.k = e.k + 1;
                programar(s);
            }
        } else {
            int r = proc[e.proceso].v[e.indice].recurso;
            rec[r].libres++;
            atender(r, e.t);                    /* primero quien ya esperaba */
            int sig = e.indice + 1;
            if (sig == proc[e.proceso].n) { atendidos++; espera_total += e.espera; }
            else encolar(e.proceso, sig, e.espera, e.t);
        }
    }
    printf("=== RESULTADOS ===\n");
}

void hs_mostrar_atendidos(void) { printf("  pacientes_atendidos = %d\n", atendidos); }

void hs_mostrar_espera(void) {
    printf("  espera_promedio = %.2f minutos\n", atendidos ? espera_total / atendidos : 0.0);
}

void hs_mostrar_ocupacion(int r) {
    printf("  ocupacion(%s) = %.2f %%\n", rec[r].nombre, 100 * rec[r].ocupado / (rec[r].capacidad * T));
}
