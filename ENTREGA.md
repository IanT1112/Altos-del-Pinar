# Nota de entrega · Caso 08

**Ian Tapia Bravo · Altos del Pinar · 29/12/2026**

**Aplicación en línea:** https://altos-del-pinar-jerauah8uke9npfwqgeltt.streamlit.app/

**Código:** https://github.com/IanT1112/Altos-del-Pinar

**Herramientas:** Claude Code para construirlo; Python, SQLite, FastAPI y Streamlit para ejecutarlo. No se usó n8n.

## Rutas y responsables

- **A.** Llamada agendada sin respuesta → setter → 10 envíos simulados → se detiene con el pago inicial.
- **B.** Inasistencia al Zoom → closer → 10 tareas manuales: revisa, aprueba y envía → se detiene con el pago inicial.
- **C.** Asistió al Zoom y no separó → closer → 10 envíos simulados → se detiene con el pago inicial.

Diagramas: [flujo de cada ruta](documentation/flujos.md) y [BPMN](documentation/bpmn.md).

**Intervalos:** días 0, 1, 2, 4, 6, 9, 13, 17, 22 y 30. Hay más contacto al inicio, cuando el interés es reciente, y luego
se espacia para no saturar al lead. El primer paso coincide con la hora del evento.

## Qué se entrega

| Pedido | Dónde está |
|---|---|
| Código ejecutable | [backend/](backend/) y [scripts/run_case.py](scripts/run_case.py) |
| Tablero | [streamlit_app/app.py](streamlit_app/app.py) |
| Salida inicial | [Tablero](outputs/01_salida_inicial.json) y [30 pasos](outputs/01_seguimientos_inicial.csv) |
| Reto, antes de aceptar | [02_reservas_antes.json](outputs/02_reservas_antes.json) |
| Reto, después de aceptar | [03_reservas_despues.json](outputs/03_reservas_despues.json) |

**Control rápido:** 3 oportunidades con seguimiento, 1 pagada, 30 pasos y 1 duplicado descartado sin plan adicional.

## Cómo reproducirlo

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\run_case.py
.venv\Scripts\python -m streamlit run streamlit_app\app.py
```

`run_case.py` procesa el CSV y el reto desde cero, y termina con `RESULTADO: CORRECTO`.

**Para repetir el reto en el tablero:** abre **Reto X01/X02** y pulsa el botón 1, el 2 dos veces y el 3.
X01 queda a las 10:00, la repetición de X02 no crea otra solicitud y X02 queda a las 11:00.
Para empezar otra vez, pulsa **Reiniciar demostración** en el tablero.

## Qué probé yo

- Importé el CSV del caso desde el tablero local.
- Publiqué la aplicación en Streamlit Community Cloud.

Claude Code ejecutó las 48 pruebas automatizadas y la reproducción completa del caso.

## Mis decisiones y los problemas que tuve

- **Sin acceso a n8n:** no pude usarlo, así que trabajé la automatización en código. Con n8n me habría ahorrado trabajo.
- **Claude Code:** lo elegí porque era la herramienta a la que sí tenía acceso.
- **Diagramas BPMN:** los usé para que la automatización se entienda mejor.
- **RAG:** lo incluí para consultar y entender mejor la información del proyecto.
- **Agente de IA:** lo incluí para obtener mejores respuestas, ya que también consulta el estado de cada lead.

## Dificultad técnica resuelta

Dos solicitudes simultáneas podían ver libre el mismo horario. Ahora la base de datos admite una sola reserva por horario,
así que solo una gana. Se comprueba con 12 solicitudes a la vez.

## Limitación

Los envíos se simulan al pulsar un botón: no hay un programador automático. Además, la alternativa ofrecida
no queda bloqueada hasta que el comprador la acepta.

## Traslado de la ruta B a GoHighLevel

1. **Inicia:** la cita de Zoom cambia a *No Show* y el contacto entra al workflow.
2. **Programa:** diez pasos con *Wait* y *Add Task* para que el closer revise y envíe video, foto o audio.
3. **Detiene:** al registrar el pago inicial, la oportunidad pasa a *Won* y el contacto sale del workflow.
