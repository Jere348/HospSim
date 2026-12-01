"use strict";
const $ = (id) => document.getElementById(id);
const ta = $("ta"), capa = $("capa"), gutter = $("gutter");
const KW = /^(recurso|proceso|etapa|usa|durante|generar|pacientes|cada|hacia|simular|mostrar)$/;
const UN = /^(minutos|minuto|horas|hora)$/;
const ME = /^(pacientes_atendidos|espera_promedio|ocupacion)$/;
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
let errLinea = 0, ejemplos = [];

function resaltar(src) {
  return esc(src).replace(/(\/\/[^\n]*)|([A-Za-z_][A-Za-z0-9_]*)|(\d+(?:\.\d+)?)/g, (m, c, w, n) =>
    c ? `<span class="c">${c}</span>` :
    n ? `<span class="n">${n}</span>` :
    KW.test(w) ? `<span class="k">${w}</span>` :
    UN.test(w) ? `<span class="u">${w}</span>` :
    ME.test(w) ? `<span class="m">${w}</span>` : m);
}

function render() {
  const t = ta.value, n = t.split("\n").length;
  const banda = errLinea ? `<div class="banda" style="top:calc(var(--pad) + ${errLinea - 1} * var(--lh))"></div>` : "";
  capa.innerHTML = banda + resaltar(t) + "\n";
  gutter.innerHTML = Array.from({length: n}, (_, i) => i + 1 === errLinea ? `<span class="e">${i + 1}</span>` : i + 1).join("\n");
  try { localStorage.setItem("hospsim.codigo", t); } catch {}
  sync();
}
function sync() {
  capa.scrollTop = ta.scrollTop; capa.scrollLeft = ta.scrollLeft; gutter.scrollTop = ta.scrollTop;
}
ta.addEventListener("input", () => { errLinea = 0; render(); });
ta.addEventListener("scroll", sync);
ta.addEventListener("keydown", (e) => {
  if (e.key === "Tab" && !e.shiftKey) {
    e.preventDefault();
    document.execCommand("insertText", false, "    "); // conserva el historial de deshacer
  }
});
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); correr("ejecutar"); }
});

function saltar(n) {
  errLinea = n; render(); ta.focus();
  const pos = ta.value.split("\n").slice(0, n - 1).join("\n").length + (n > 1 ? 1 : 0);
  ta.setSelectionRange(pos, pos);
  ta.scrollTop = Math.max(0, (n - 4) * 21);
  sync();
}

function pestana(nombre) {
  document.querySelectorAll("[data-tab]").forEach((b) => {
    const a = b.dataset.tab === nombre;
    b.classList.toggle("activa", a); b.setAttribute("aria-selected", a);
  });
  document.querySelectorAll(".vista").forEach((v) => v.classList.toggle("activa", v.id === "v-" + nombre));
}
document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => pestana(b.dataset.tab)));

// Convierte el texto en nodos; las líneas con "línea N" son botones que saltan al editor.
function volcar(pre, texto, esError) {
  pre.textContent = "";
  texto.split("\n").forEach((l, i, a) => {
    const m = /l[ií]nea (\d+)/i.exec(l);
    const nl = i < a.length - 1 ? "\n" : "";
    if (m) {
      const b = document.createElement("button");
      b.className = "salto"; b.textContent = l; b.title = `Ir a la línea ${m[1]}`;
      b.addEventListener("click", () => saltar(+m[1]));
      pre.append(b, nl);
    } else if (esError) {
      const s = document.createElement("span"); s.className = "err"; s.textContent = l + nl; pre.append(s);
    } else pre.append(l + nl);
  });
}

function tarjetas(txt) {
  const box = $("tarjetas"); box.textContent = "";
  const at = /pacientes_atendidos = (\d+)/.exec(txt), ep = /espera_promedio = ([\d.]+)/.exec(txt);
  const oc = [...txt.matchAll(/ocupacion\((\w+)\) = ([\d.]+) %/g)];
  if (!at && !ep && !oc.length) return;
  const tj = (et, v) => `<div><small>${et}</small><b>${v}</b></div>`;
  let h = '<div class="tarj">' + (at ? tj("Pacientes atendidos", at[1]) : "") + (ep ? tj("Espera promedio (min)", ep[1]) : "") + "</div>";
  if (oc.length) h += '<div class="barra-oc">' + oc.map(([, r, p]) =>
    `<div class="fila"><span>Ocupación: ${esc(r)}</span><span>${p} %</span></div>` +
    `<div class="pista" role="progressbar" aria-label="Ocupación de ${esc(r)}" aria-valuenow="${p}" aria-valuemin="0" aria-valuemax="100"><i style="width:${Math.min(100, p)}%"></i></div>`
  ).join('<div style="height:8px"></div>') + "</div>";
  box.innerHTML = h;
}

const DESTINO = {ejecutar: "consola", nativo: "consola", tokens: "tokens", ir: "ir", llvm: "llvm"};
const botones = document.querySelectorAll("[data-modo]");
let enNavegador = false, ocupado = true, compilador = null;

function actualizarBotones() {
  botones.forEach((b) => b.disabled = ocupado || (enNavegador && b.dataset.modo === "nativo"));
}

function compilarEnNavegador(codigo, modo) {
  if (!compilador) {
    $("estado").textContent = "Cargando compilador…";
    compilador = new Worker("compilador.js");
  }
  return new Promise((resolve, reject) => {
    compilador.onerror = (e) => reject(new Error(e.message || "No se pudo iniciar el compilador"));
    compilador.onmessage = ({data}) => {
      if (data.listo) $("estado").textContent = "Compilando…";
      else if (data.error) reject(new Error(data.error));
      else resolve(data.resultado);
    };
    compilador.postMessage({codigo, modo});
  });
}

async function correr(modo) {
  if (ocupado || (enNavegador && modo === "nativo")) return;
  ocupado = true;
  actualizarBotones();
  $("estado").textContent = "Compilando…";
  let r;
  try {
    if (enNavegador) {
      r = await compilarEnNavegador(ta.value, modo);
    } else {
      const res = await fetch("/api/compilar", {method: "POST", body: JSON.stringify({codigo: ta.value, modo})});
      r = await res.json();
      if (!res.ok) r = {ok: false, salida: "", errores: r.error || "Error " + res.status, ms: 0};
    }
  } catch (e) {
    compilador?.terminate();
    compilador = null;
    const mensaje = enNavegador ? "Falló el compilador del navegador" : "No se pudo contactar con el servidor";
    r = {ok: false, salida: "", errores: `${mensaje}: ${e.message}`, codigo: -1, ms: 0};
  } finally {
    ocupado = false;
    actualizarBotones();
  }
  const dest = DESTINO[modo], todo = [r.salida, r.errores].filter(Boolean).join("\n");
  volcar($("t-" + dest), todo || (r.ok ? "(sin salida)" : ""), !r.ok);
  if (dest === "consola") tarjetas(r.salida || ""); else if (modo !== "tokens") $("tarjetas").textContent = "";
  $("estado").innerHTML = `<span class="${r.ok ? "ok" : "err"}">${r.ok ? "OK" : "Error"}</span> · ${r.ms} ms`;
  pestana(dest);
  const m = !r.ok && /l[ií]nea (\d+)/i.exec(todo);
  errLinea = m ? +m[1] : 0; render();
}
botones.forEach((b) => b.addEventListener("click", () => correr(b.dataset.modo)));

$("b-limpiar").addEventListener("click", () => { ta.value = ""; errLinea = 0; render(); ta.focus(); });
$("b-descargar").addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([ta.value], {type: "text/plain;charset=utf-8"}));
  a.download = "programa.txt"; a.click(); URL.revokeObjectURL(a.href);
});
$("ejemplos").addEventListener("change", (e) => {
  const x = ejemplos[e.target.value];
  if (x) { ta.value = x.codigo; errLinea = 0; render(); }
  e.target.value = "";
});

// Divisor arrastrable
const divisor = $("divisor"), ed = $("p-editor"), sal = $("p-salida");
function ancho(px) {
  const total = $("area").clientWidth - 6, w = Math.min(Math.max(px, 200), total - 200);
  ed.style.flex = `0 0 ${w}px`; sal.style.flex = "1 1 0";
}
divisor.addEventListener("pointerdown", (e) => {
  divisor.setPointerCapture(e.pointerId);
  const mover = (m) => ancho(m.clientX - $("area").getBoundingClientRect().left);
  divisor.addEventListener("pointermove", mover);
  divisor.addEventListener("pointerup", () => divisor.removeEventListener("pointermove", mover), {once: true});
});
divisor.addEventListener("keydown", (e) => {
  const d = {ArrowLeft: -30, ArrowRight: 30}[e.key];
  if (d) { e.preventDefault(); ancho(ed.getBoundingClientRect().width + d); }
});

async function cargarEjemplos(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const datos = await res.json();
  if (!Array.isArray(datos)) throw new Error("Formato de ejemplos inválido");
  return datos;
}

(async () => {
  actualizarBotones();
  try {
    ejemplos = await cargarEjemplos("/api/ejemplos");
  } catch {
    enNavegador = true;
    document.querySelector('[data-modo="nativo"]').title = "Requiere ejecutar el IDE localmente (python web/servidor.py).";
    try {
      ejemplos = await cargarEjemplos("ejemplos.json");
    } catch (e) {
      $("estado").textContent = `No se pudieron cargar los ejemplos: ${e.message}`;
    }
  }
  $("ejemplos").append(...ejemplos.map((x, i) => new Option(x.nombre, i)));
  let g = null;
  try { g = localStorage.getItem("hospsim.codigo"); } catch {}
  ta.value = g ?? (ejemplos.find((x) => x.nombre === "atencion") || {codigo: ""}).codigo;
  render();
  ocupado = false;
  actualizarBotones();
})();
