// Utilidades compartidas. Los datos siempre se insertan como texto, nunca como HTML.
const $ = (id) => document.getElementById(id);
const fecha = (v) => (v ? v.replace("T", " ").slice(0, 16) : "—");

async function api(ruta, metodo = "GET", cuerpo) {
  const r = await fetch("/api" + ruta, {
    method: metodo,
    headers: cuerpo ? { "Content-Type": "application/json" } : {},
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof datos.detail === "string" ? datos.detail : `Error ${r.status}`);
  return datos;
}

function aviso(texto, error = false) {
  $("aviso").textContent = texto;
  $("aviso").className = error ? "error" : "";
}

function tabla(id, columnas, filas) {
  const t = document.createElement("table");
  const cab = t.createTHead().insertRow();
  columnas.forEach((c) => cab.appendChild(Object.assign(document.createElement("th"), { textContent: c })));
  const cuerpo = t.createTBody();
  filas.forEach((f) => {
    const tr = cuerpo.insertRow();
    f.forEach((v) => tr.insertCell().append(v ?? "—"));
  });
  if (!filas.length) cuerpo.insertRow().insertCell().append("Sin datos");
  $(id).replaceChildren(t);
}

function boton(texto, accion) {
  const b = Object.assign(document.createElement("button"), { textContent: texto });
  b.onclick = () => ejecutar(accion);
  return b;
}

async function ejecutar(accion) {
  try {
    const mensaje = await accion();
    await cargar();
    aviso(mensaje || "Actualizado");
  } catch (e) { aviso(e.message, true); }
}

function iniciar() {
  const refrescar = () => cargar().catch((e) => aviso(e.message, true));
  refrescar();
  setInterval(refrescar, 10000);
}
