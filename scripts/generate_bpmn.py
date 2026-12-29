"""Genera los diagramas BPMN 2.0 (.bpmn, abrir en demo.bpmn.io) y su vista .svg."""
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

OUT = Path(__file__).resolve().parents[1] / "documentation" / "bpmn"
TAM = {"start": (36, 36), "end": (36, 36), "xor": (50, 50)}
TAREA = (130, 70)
TAGS = {"start": "startEvent", "end": "endEvent", "xor": "exclusiveGateway", "msg": "startEvent",
        "user": "userTask", "service": "serviceTask", "timer": "intermediateCatchEvent"}
TAM["msg"] = TAM["timer"] = (36, 36)

# carriles: (nombre, alto) · nodos: id: (tipo, texto, centro_x, centro_y) · flujos: (origen, destino, texto, [puntos])
SEGUIMIENTO = {
    "nombre": "Seguimiento comercial", "ancho": 1530,
    "carriles": [("Sistema", 330), ("Setter / Closer", 170)],
    "nodos": {
        "inicio": ("msg", "Evento recibido", 80, 110),
        "nuevo": ("xor", "¿evento_id nuevo?", 190, 110),
        "dup": ("end", "Registrar duplicado", 190, 260),
        "pago": ("xor", "¿PAGO_INICIAL?", 320, 110),
        "detener": ("service", "Marcar pagada y detener pasos", 460, 260),
        "finpago": ("end", "Cierre por pago", 620, 260),
        "plan": ("service", "Crear plan de 10 pasos (A, B o C)", 460, 110),
        "espera": ("timer", "Fecha del paso", 620, 110),
        "activa": ("xor", "¿Sigue activa?", 750, 110),
        "finact": ("end", "Detenida por pago", 750, 260),
        "ruta": ("xor", "¿Ruta B?", 890, 110),
        "revisar": ("user", "Closer revisa y aprueba material", 890, 415),
        "enviarb": ("user", "Closer envía (simulado)", 1080, 415),
        "enviar": ("service", "Simular envío (A y C)", 1080, 110),
        "mas": ("xor", "¿Quedan pasos?", 1260, 110),
        "fin": ("end", "Fin del ciclo", 1420, 110),
    },
    "flujos": [
        ("inicio", "nuevo", "", []), ("nuevo", "dup", "No", []), ("nuevo", "pago", "Sí", []),
        ("pago", "detener", "Sí", [(320, 260)]), ("detener", "finpago", "", []), ("pago", "plan", "No", []),
        ("plan", "espera", "", []), ("espera", "activa", "", []), ("activa", "finact", "No", []),
        ("activa", "ruta", "Sí", []), ("ruta", "revisar", "Sí", []), ("revisar", "enviarb", "", []),
        ("ruta", "enviar", "No", []), ("enviar", "mas", "", []), ("enviarb", "mas", "", [(1260, 415)]),
        ("mas", "fin", "No", []), ("mas", "espera", "Sí", [(1260, 35), (620, 35)]),
    ],
}
RESERVAS = {
    "nombre": "Conflicto de reservas", "ancho": 1560,
    "carriles": [("Comprador", 160), ("Sistema de reservas", 400)],
    "nodos": {
        "pide": ("msg", "Solicita horario", 80, 80),
        "registrar": ("service", "Registrar solicitud única", 220, 250),
        "rep": ("xor", "¿Repetida?", 370, 250),
        "finrep": ("end", "Devolver resultado existente", 370, 440),
        "insertar": ("service", "Intentar reserva atómica (UNIQUE)", 520, 250),
        "gano": ("xor", "¿Obtuvo el horario?", 680, 250),
        "conf": ("end", "Reserva confirmada", 680, 440),
        "buscar": ("service", "Buscar siguiente horario libre", 850, 250),
        "hay": ("xor", "¿Hay alternativa?", 1010, 250),
        "sin": ("end", "Sin disponibilidad", 1010, 440),
        "aceptar": ("user", "Acepta la alternativa", 1160, 80),
        "insertar2": ("service", "Guardar estado y reservar alternativa", 1160, 250),
        "gano2": ("xor", "¿Sigue libre?", 1320, 250),
        "conf2": ("end", "Alternativa confirmada", 1450, 250),
    },
    "flujos": [
        ("pide", "registrar", "", [(80, 250)]), ("registrar", "rep", "", []), ("rep", "finrep", "Sí", []),
        ("rep", "insertar", "No", []), ("insertar", "gano", "", []), ("gano", "conf", "Sí", []),
        ("gano", "buscar", "No", []), ("buscar", "hay", "", []), ("hay", "sin", "No", []),
        ("hay", "aceptar", "Sí", [(1010, 80)]), ("aceptar", "insertar2", "", []), ("insertar2", "gano2", "", []),
        ("gano2", "conf2", "Sí", []), ("gano2", "buscar", "No", [(1320, 520), (850, 520)]),
    ],
}


def borde(n, hacia):
    """Punto del borde del nodo en dirección (horizontal o vertical) al siguiente punto."""
    tipo, _, x, y = n
    w, h = TAM.get(tipo, TAREA)
    dx, dy = hacia[0] - x, hacia[1] - y
    if abs(dx) >= abs(dy):
        return x + (w / 2 if dx > 0 else -w / 2), y
    return x, y + (h / 2 if dy > 0 else -h / 2)


def ruta(d, f):
    a, b = d["nodos"][f[0]], d["nodos"][f[1]]
    medios = f[3]
    return [borde(a, (medios or [b[2:]])[0]), *medios, borde(b, (medios or [a[2:]])[-1])]


def carril_de(d, y):
    base = 0
    for i, (_, alto) in enumerate(d["carriles"]):
        if y < base + alto:
            return i
        base += alto


def bpmn(d):
    X = 40  # espacio para el rótulo del pool y del carril
    p, di = [], []
    p.append('<laneSet id="lanes">')
    y = 0
    for i, (nombre, alto) in enumerate(d["carriles"]):
        refs = "".join(f"<flowNodeRef>{k}</flowNodeRef>" for k, n in d["nodos"].items() if carril_de(d, n[3]) == i)
        p.append(f"<lane id=\"lane{i}\" name={quoteattr(nombre)}>{refs}</lane>")
        di.append(f'<bpmndi:BPMNShape id="lane{i}_di" bpmnElement="lane{i}" isHorizontal="true">'
                  f'<dc:Bounds x="{X-10}" y="{y}" width="{d["ancho"]-30}" height="{alto}"/></bpmndi:BPMNShape>')
        y += alto
    p.append("</laneSet>")
    for k, (tipo, texto, cx, cy) in d["nodos"].items():
        io = "".join(f"<incoming>f{i}</incoming>" for i, f in enumerate(d["flujos"]) if f[1] == k)
        io += "".join(f"<outgoing>f{i}</outgoing>" for i, f in enumerate(d["flujos"]) if f[0] == k)
        extra = {"msg": f'<messageEventDefinition id="{k}_m"/>',
                 "timer": f'<timerEventDefinition id="{k}_t"/>'}.get(tipo, "")
        p.append(f"<{TAGS[tipo]} id=\"{k}\" name={quoteattr(texto)}>{io}{extra}</{TAGS[tipo]}>")
        w, h = TAM.get(tipo, TAREA)
        marca = ' isMarkerVisible="true"' if tipo == "xor" else ""
        etiqueta = (f'<bpmndi:BPMNLabel><dc:Bounds x="{cx+X+(-108 if tipo == "xor" else -50)}" '
                    f'y="{cy-52 if tipo == "xor" else cy-46 if tipo == "msg" else cy+22}" width="100" height="28"/></bpmndi:BPMNLabel>'
                    if tipo in TAM else "")
        di.append(f'<bpmndi:BPMNShape id="{k}_di" bpmnElement="{k}"{marca}>'
                  f'<dc:Bounds x="{cx+X-w/2}" y="{cy-h/2}" width="{w}" height="{h}"/>{etiqueta}</bpmndi:BPMNShape>')
    for i, f in enumerate(d["flujos"]):
        nombre = f" name={quoteattr(f[2])}" if f[2] else ""
        p.append(f'<sequenceFlow id="f{i}" sourceRef="{f[0]}" targetRef="{f[1]}"{nombre}/>')
        puntos = "".join(f'<di:waypoint x="{x+X}" y="{y_}"/>' for x, y_ in ruta(d, f))
        di.append(f'<bpmndi:BPMNEdge id="f{i}_di" bpmnElement="f{i}">{puntos}</bpmndi:BPMNEdge>')
    total = sum(a for _, a in d["carriles"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" id="defs" targetNamespace="https://altosdelpinar.example/bpmn">
<collaboration id="colab"><participant id="pool" name={quoteattr(d["nombre"])} processRef="proceso"/></collaboration>
<process id="proceso" isExecutable="false">
{chr(10).join(p)}
</process>
<bpmndi:BPMNDiagram id="diagrama"><bpmndi:BPMNPlane id="plano" bpmnElement="colab">
<bpmndi:BPMNShape id="pool_di" bpmnElement="pool" isHorizontal="true"><dc:Bounds x="0" y="0" width="{d['ancho']}" height="{total}"/></bpmndi:BPMNShape>
{chr(10).join(di)}
</bpmndi:BPMNPlane></bpmndi:BPMNDiagram>
</definitions>
"""


def lineas(texto, ancho):
    out = [""]
    for palabra in texto.split():
        if len(out[-1]) + len(palabra) > ancho and out[-1]:
            out.append("")
        out[-1] = (out[-1] + " " + palabra).strip()
    return out


def texto_svg(txt, x, y, ancho=18, ancla="middle"):
    ls = lineas(txt, ancho)
    return "".join(f'<text x="{x}" y="{y + i*14}" text-anchor="{ancla}">{escape(t)}</text>' for i, t in enumerate(ls))


def svg(d):
    X, total, s = 40, sum(a for _, a in d["carriles"]), []
    y = 0
    for nombre, alto in d["carriles"]:
        s.append(f'<rect x="1" y="{y+1}" width="{d["ancho"]-2}" height="{alto-1}" fill="#fff" stroke="#555"/>'
                 f'<text transform="translate(20 {y+alto/2}) rotate(-90)" text-anchor="middle" font-weight="bold">{escape(nombre)}</text>')
        y += alto
    for f in d["flujos"]:
        pts = [(x + X, y_) for x, y_ in ruta(d, f)]
        s.append(f'<polyline points="{" ".join(f"{a},{b}" for a, b in pts)}" fill="none" stroke="#333" marker-end="url(#m)"/>')
        if f[2]:
            (x1, y1), (x2, y2) = pts[:2]
            dx, dy = (18 if x2 > x1 else -18 if x2 < x1 else 14), (18 if y2 > y1 else -10 if y2 < y1 else -6)
            s.append(f'<text x="{x1+dx}" y="{y1+dy}" text-anchor="middle" fill="#1f6b43" font-weight="bold">{f[2]}</text>')
    for tipo, texto, cx, cy in d["nodos"].values():
        cx += X
        if tipo == "xor":
            s.append(f'<path d="M{cx} {cy-25}l25 25-25 25-25-25z" fill="#fff6d8" stroke="#333"/>'
                     f'<path d="M{cx-7} {cy-7}l14 14m0-14l-14 14" stroke="#333" stroke-width="3"/>'
                     + texto_svg(texto, cx - 14, cy - 18 - 14 * len(lineas(texto, 12)), 12, "end"))
        elif tipo in TAM:
            s.append(f'<circle cx="{cx}" cy="{cy}" r="18" fill="{"#fbe3e3" if tipo == "end" else "#e3f3e8"}" '
                     f'stroke="#333" stroke-width="{4 if tipo == "end" else 1.5}"/>')
            if tipo == "msg":
                s.append(f'<path d="M{cx-9} {cy-6}h18v12h-18zl9 7 9-7" fill="none" stroke="#333"/>')
            if tipo == "timer":
                s.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="#333"/><path d="M{cx} {cy-9}v9h7" fill="none" stroke="#333"/>')
            s.append(texto_svg(texto, cx, cy - 26 if tipo == "msg" else cy + 34))
        else:
            n = len(lineas(texto, 18))
            s.append(f'<rect x="{cx-65}" y="{cy-35}" width="130" height="70" rx="9" fill="{"#e4edf9" if tipo == "user" else "#f2f2f2"}" stroke="#333"/>'
                     f'<text x="{cx-58}" y="{cy-22}" font-size="9" fill="#555">{"usuario" if tipo == "user" else "sistema"}</text>'
                     + texto_svg(texto, cx, cy + 6 - (n - 1) * 7))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {d["ancho"]} {total}" font-family="sans-serif" font-size="12">'
            '<defs><marker id="m" markerWidth="9" markerHeight="9" refX="8" refY="4" orient="auto"><path d="M0 0l8 4-8 4z" fill="#333"/></marker></defs>'
            + "".join(s) + "</svg>")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for archivo, d in (("seguimiento_comercial", SEGUIMIENTO), ("conflicto_reservas", RESERVAS)):
        (OUT / f"{archivo}.bpmn").write_text(bpmn(d), encoding="utf-8")
        (OUT / f"{archivo}.svg").write_text(svg(d), encoding="utf-8")
        print(OUT / archivo)
