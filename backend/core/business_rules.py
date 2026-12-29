"""Reglas comerciales.

PROVISIONAL: intervalos, etiquetas y objetivos son parámetros de demostración
y están pendientes de aprobación del equipo comercial.
"""
from dataclasses import dataclass

PAGO_INICIAL = "PAGO_INICIAL"

# Días desde el evento inicial. Contacto denso al inicio (interés más reciente)
# y cada vez más espaciado para no saturar al lead.
INTERVALOS_DIAS = (0, 1, 2, 4, 6, 9, 13, 17, 22, 30)
TIPOS_CONTENIDO = ("video", "foto", "audio")

ENVIO_SIMULADO = "ENVIO_SIMULADO"
TAREA_MANUAL = "TAREA_MANUAL"


@dataclass(frozen=True)
class Ruta:
    codigo: str
    descripcion: str
    rol: str  # prefijo obligatorio del responsable
    tipo_accion: str
    pasos: tuple[tuple[str, str], ...]  # (etiqueta, objetivo)


RUTAS = {
    "A": Ruta("A", "Llamada agendada sin respuesta", "Setter", ENVIO_SIMULADO, (
        ("presentación", "Retomar el contacto tras la llamada sin respuesta"),
        ("entorno", "Recordar qué motivó su interés"),
        ("beneficios", "Explicar qué resolverá en la llamada"),
        ("testimonio", "Generar confianza"),
        ("ubicación", "Resolver la duda de dónde está el proyecto"),
        ("preguntas frecuentes", "Identificar la principal duda"),
        ("beneficios", "Proponer reagendar la llamada"),
        ("entorno", "Mantener presente el proyecto"),
        ("testimonio", "Confirmar si sigue interesado"),
        ("despedida", "Cerrar el ciclo y dejar abierta la conversación"),
    )),
    "B": Ruta("B", "Inasistencia al Zoom", "Closer", TAREA_MANUAL, (
        ("resumen del Zoom", "Mostrar comprensión por la inasistencia y ofrecer reprogramar"),
        ("entorno", "Recuperar el interés previo al Zoom"),
        ("beneficios", "Explicar qué verá en el Zoom"),
        ("testimonio", "Generar confianza"),
        ("ubicación", "Aportar contexto del proyecto"),
        ("preguntas frecuentes", "Detectar qué impidió la asistencia"),
        ("avance de obra", "Compartir solo material validado del proyecto"),
        ("entorno", "Proponer un nuevo horario de Zoom"),
        ("testimonio", "Confirmar si sigue interesado"),
        ("despedida", "Cerrar el ciclo y dejar abierta la conversación"),
    )),
    "C": Ruta("C", "Asistió al Zoom y aún no separó", "Closer", ENVIO_SIMULADO, (
        ("resumen del Zoom", "Agradecer y resumir lo conversado"),
        ("entorno", "Reforzar lo que más le interesó"),
        ("preguntas frecuentes", "Identificar la objeción principal"),
        ("testimonio", "Generar confianza para decidir"),
        ("ubicación", "Resolver dudas de ubicación"),
        ("proceso de separación", "Explicar que el closer confirma las condiciones"),
        ("avance de obra", "Compartir solo material validado del proyecto"),
        ("beneficios", "Retomar la decisión de separar"),
        ("testimonio", "Confirmar si sigue evaluando"),
        ("despedida", "Cerrar el ciclo y dejar abierta la conversación"),
    )),
}

# Estados
ACTIVA, PAGADA = "ACTIVA", "PAGADA"
PENDIENTE, APROBADO, ENVIADO, DETENIDO = "PENDIENTE", "APROBADO", "ENVIADO", "DETENIDO"
ESTADOS_ABIERTOS = (PENDIENTE, APROBADO)

# DETENIDO no se asigna a mano: solo lo produce un pago o un cambio de ruta.
TRANSICIONES = {
    ENVIO_SIMULADO: {PENDIENTE: {ENVIADO}},
    TAREA_MANUAL: {PENDIENTE: {APROBADO}, APROBADO: {ENVIADO, PENDIENTE}},
}

# Temas que nunca se afirman sin un documento que declare respaldarlos
# (campo `respalda` en los metadatos del documento).
TEMAS_SENSIBLES = {
    "precio": r"\bprecios?\b|\bcuestan?\b|\bcost(?:o|os|ar)\b|\bvalen?\b|\btarifas?\b|\bdescuentos?\b|\bcuotas?\b|\bfinancia\w*|\bcu[aá]nto\s+(?:sale|est[aá]|es)\b",
    "disponibilidad": r"\bdisponib\w+|\blotes?\s+(?:libres?|quedan?)\b|\bquedan?\b.*\blotes?\b|\bstock\b",
    "titulo de propiedad": r"\bt[ií]tulos?\b|\bsunarp\b|\bescrituras?\b|\bpartida registral\b|\bsaneado\w*|\bindependizad\w*",
    "permisos": r"\bpermisos?\b|\blicencias?\b|\bhabilitaci[oó]n\b|\bmunicipal\w*",
    "rentabilidad": r"\brentab\w+|\bretornos?\b|\bplusval[ií]a\b|\bganancias?\b|\bvaloriza\w*|\bganar[eé]?\b",
    "avance de obra": r"\bavances?\s+de\s+(?:la\s+)?obras?\b|\bavanzad\w*|\bconstru(?:id|cci)\w*|\bobras?\b",
    "fecha de entrega": r"\bfechas?\s+de\s+entrega\b|\bentreg(?:a|an|ar|ar[aá]n?)\b",
}
