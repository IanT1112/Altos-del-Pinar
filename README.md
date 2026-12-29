# Caso 08 · Altos del Pinar

Sistema de seguimiento comercial y reservas para el caso «Dos clientes solicitan la misma cita».
Autor: Ian Tapia Bravo. Construido con Python y Claude Code. Todos los datos y envíos son simulados.

**Aplicación en línea:** https://altos-del-pinar-jerauah8uke9npfwqgeltt.streamlit.app/

Resumen para el evaluador: [ENTREGA.md](ENTREGA.md).

## Cómo ejecutarlo

Requiere Python 3.11 o superior, unos 2 GB libres e internet en la primera ejecución. En PowerShell, desde esta carpeta:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn backend.main:app
```

En Linux o macOS usa `python3 -m venv .venv` y `.venv/bin/python`.

1. Abre http://127.0.0.1:8000 y pulsa **Importar data/events.csv**.
2. Comprueba 3 oportunidades activas, 1 pagada, 30 acciones pendientes y 1 duplicado descartado.
3. En **Reservas**, pulsa **Ejecutar prueba X01/X02**.

La API se puede probar en http://127.0.0.1:8000/docs. El tablero se actualiza cada 10 segundos.

La primera consulta al asistente descarga el modelo multilingüe (unos 470 MB). Si no se puede descargar,
se usa una búsqueda por palabras y la respuesta lo indica en `embedding: hashing`.

## Versión en Streamlit

```powershell
.venv\Scripts\python -m streamlit run streamlit_app\app.py
```

Usa los mismos servicios que la API, con una base temporal por visitante y sin LLM. Para publicarla en Streamlit
Community Cloud, indica `streamlit_app/app.py` como archivo principal. Allí se instalan las dependencias ligeras de
`streamlit_app/requirements.txt` y el asistente busca por palabras, no por significado.

## Cómo repetir las pruebas

```powershell
.venv\Scripts\python scripts\run_case.py    # caso completo; regenera outputs/
.venv\Scripts\python -m pytest              # pruebas automatizadas
```

`run_case.py` usa una base temporal, así que siempre parte de cero. Para repetir el reto en el navegador,
pulsa **Reiniciar demostración** en el tablero (borra todos los datos) y ejecuta la prueba otra vez.

| Salida | Contenido |
|---|---|
| `outputs/01_salida_inicial.json` | Importación y tablero inicial |
| `outputs/01_seguimientos_inicial.csv` | Los 30 pasos generados |
| `outputs/02_reservas_antes.json` | X01 a las 10:00; X02 con alternativa a las 11:00 |
| `outputs/03_reservas_despues.json` | X02 confirmado a las 11:00 |
| `outputs/04_reto_paso_a_paso.json` | Resultado de cada solicitud, incluida la repetición |

## Las tres rutas

| Ruta | Evento inicial | Responsable | Acciones | Parada |
|---|---|---|---|---|
| A | Llamada agendada sin respuesta | Setter | 10 envíos simulados | Pago inicial |
| B | Inasistencia al Zoom | Closer | 10 tareas manuales: revisar, aprobar y enviar | Pago inicial |
| C | Asistió al Zoom y no separó | Closer | 10 envíos simulados | Pago inicial |

Los pasos ocurren los días 0, 1, 2, 4, 6, 9, 13, 17, 22 y 30. Son más frecuentes al inicio, cuando el interés es reciente,
y luego se espacian para no saturar al lead. **Son valores de demostración pendientes de aprobación comercial.**

Un cambio de ruta también detiene los pasos pendientes de la ruta anterior.

## Traslado de la ruta B a GoHighLevel

1. **Evento inicial:** el estado de la cita de Zoom cambia a *No Show* y el contacto entra al workflow.
2. **Acciones:** diez pasos con *Wait* y *Add Task* asignados al closer, que revisa y envía video, foto o audio.
3. **Condición de parada:** al registrar el pago inicial, la oportunidad pasa a *Won* y el contacto sale del workflow.

## LLM opcional

Sin LLM, el RAG muestra los fragmentos y sus fuentes. Para activarlo, copia `.env.example` como `.env`, completa
`OPENAI_API_KEY` y pon `PINAR_LLM_ENABLED=true`. Tener la clave en el entorno no basta: así se evitan costos accidentales.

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

Si primero se consulta la disponibilidad y después se guarda, dos solicitudes simultáneas pueden ver libre el mismo horario.
Se resolvió con una restricción única por horario: la base de datos acepta una sola inserción. Se prueba con 12 solicitudes a la vez.

## Limitaciones

- No hay inicio de sesión: el responsable que aprueba se indica en la petición. Úsalo solo en local.
- Los envíos vencidos se simulan al pulsar el botón o llamar a la API; no hay un programador automático.
- La alternativa ofrecida no bloquea el horario hasta que se acepta.
- No se pueden cancelar ni reprogramar reservas.
- La detección de temas sensibles usa palabras clave y puede no reconocer algunas formas de preguntar.
- La integración con OpenAI se probó con respuestas simuladas, no con la API real.
- SQLite es adecuado para esta demostración; con varios servidores convendría PostgreSQL.

## Documentación

- [Arquitectura, decisiones y comparación RAG/agente](documentation/arquitectura.md)
- [Diagramas de flujo](documentation/flujos.md)
- [Diagramas BPMN](documentation/bpmn.md)
- [Endpoints](documentation/api.md)
