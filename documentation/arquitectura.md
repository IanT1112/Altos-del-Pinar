# Arquitectura y decisiones técnicas

```mermaid
flowchart LR
  UI[Frontend HTML] --> API[backend/api]
  ST[Tablero Streamlit] --> SV
  ST --> SEL
  API --> SV[backend/services]
  API --> SEL[Selector RAG / agente]
  SV --> DB[(SQLite)]
  SEL --> RAG[backend/rag]
  SEL --> AG[backend/agents]
  AG --> DB
  AG --> RET[Recuperador]
  RAG --> RET
  RET --> CH[(ChromaDB)]
  RAG -.-> LLM[OpenAI opcional]
  AG -.-> LLM
  DOC[data/documents] --> ING[Ingesta y embeddings] --> CH
```

## Decisiones

| Tema | Decisión | Motivo |
|---|---|---|
| Duplicados | `evento_id` único e `INSERT … ON CONFLICT DO NOTHING` | La base decide; no depende del nombre del lead |
| Mismo `evento_id`, datos distintos | Se registra `CONFLICTO` y no se aplica | Evita ocultar un error de origen |
| Reserva | `UNIQUE(slot_id)` y transacción `BEGIN IMMEDIATE` | Dos solicitudes simultáneas no pueden ganar el mismo horario |
| Repetición de X02 | `UNIQUE(comprador, horario solicitado)` | Devuelve la solicitud existente |
| Pago | Marca la oportunidad y detiene los pasos en una transacción | No quedan envíos activos tras pagar |
| Agente | Sesión con `PRAGMA query_only` y herramientas de consulta | No puede escribir aunque el LLM lo intente |
| Datos sensibles | Se bloquean en código si ningún documento declara `respalda` | No depende de que el LLM obedezca |
| Fechas | Hora local de Lima, sin zona guardada | Coincide con el CSV |

## RAG frente a agente

| | RAG | Agente |
|---|---|---|
| Fuente | Documentos en ChromaDB | Documentos y base de datos |
| Control | Secuencia fija: recuperar, comprobar, redactar | Elige herramientas |
| Sin LLM | Muestra fragmentos y fuentes | Elige herramientas mediante reglas |
| Úsalo para | Qué responder, material y objetivo | Estado de un lead y borradores de mensaje |

El recuperador busca información; el LLM solo la redacta. Una respuesta del LLM con cifras ausentes del contexto se descarta.

Para habilitar un dato sensible, agrega un documento aprobado con `respalda: precio` (o el tema que corresponda)
en su cabecera y ejecuta `POST /api/rag/ingest`.

## Provisional: requiere validación comercial

- Intervalos de 0, 1, 2, 4, 6, 9, 13, 17, 22 y 30 días, etiquetas y objetivos.
- Si un lead cambia de ruta, el plan nuevo reemplaza al anterior.
- La alternativa ofrecida no bloquea el horario; se reserva al aceptar. Si otro la toma antes, se ofrece la siguiente.
- Se ofrece el siguiente horario libre del mismo closer y, si no hay, el primero libre.
- El contenido de `data/documents` es ficticio, salvo lo indicado en el enunciado.
