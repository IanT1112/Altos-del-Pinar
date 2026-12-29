# API REST

Documentación interactiva: `http://127.0.0.1:8000/docs`

| Método y ruta | Función |
|---|---|
| `POST /api/events/import` | Importa un CSV (`archivo`) o, sin archivo, `data/events.csv` |
| `POST /api/events` | Registra un evento |
| `GET /api/events/history` | Historial de procesamiento |
| `GET /api/opportunities` | Lista; filtros `estado` y `ruta` |
| `GET /api/opportunities/{id}` | Detalle con sus pasos |
| `POST /api/opportunities/{id}/followups` | Genera los 10 pasos sin duplicarlos |
| `GET /api/followups` | Pasos; filtros `oportunidad_id`, `ruta`, `estado`, `responsable` |
| `PATCH /api/followups/{id}/status` | Cambia el estado (`estado`, `actor`) |
| `POST /api/followups/run-due` | Simula envíos vencidos de A y C; `hasta` adelanta el reloj |
| `GET /api/messages` | Envíos simulados |
| `POST /api/payments` | Registra `PAGO_INICIAL` |
| `GET /api/availability` | Horarios libres |
| `GET /api/bookings` | Agenda y solicitudes |
| `POST /api/bookings` | Solicita un horario |
| `POST /api/bookings/{id}/accept` | Acepta la alternativa |
| `GET /api/bookings/history` | Cambios y capturas antes/después |
| `POST /api/rag/ingest` | Sincroniza los documentos |
| `POST /api/rag/query` | Consulta en modo RAG |
| `POST /api/agent/query` | Consulta en modo agente |
| `POST /api/assistant` | Elige con `modo`: `rag` o `agente` |
| `GET /api/assistant/history` | Consultas y fuentes usadas |
| `GET /api/dashboard` | Indicadores y próximas tareas |
| `GET /api/history` | Cambios de estado |
| `POST /api/demo/bookings` | Ejecuta la prueba X01/X02 |
| `POST /api/demo/reset` | **Borra todos los datos** y recarga la agenda |

Códigos: `201` solicitud nueva, `200` correcto o repetida, `404` no existe, `409` acción incompatible con el estado,
`422` datos inválidos. Un horario ocupado no es un error: responde `ALTERNATIVA_OFRECIDA` o `SIN_DISPONIBILIDAD`.
