# Diagramas de flujo

Los intervalos, etiquetas y objetivos son provisionales y requieren aprobación comercial.

## Procesamiento de eventos

```mermaid
flowchart TD
  A[Fila del CSV o evento por API] --> B{¿Datos válidos?}
  B -- No --> R[Registrar RECHAZADO y seguir con la siguiente fila]
  B -- Sí --> C[Insertar evento con evento_id único]
  C --> D{¿Se insertó?}
  D -- No --> E{¿Mismos datos?}
  E -- Sí --> F[Registrar DUPLICADO, sin efectos]
  E -- No --> G[Registrar CONFLICTO, sin efectos]
  D -- Sí --> P{¿Lead ya pagado?}
  P -- Sí --> I[Registrar IGNORADO]
  P -- No --> H{¿PAGO_INICIAL?}
  H -- Sí --> J[Marcar PAGADA y detener pasos pendientes]
  H -- No --> K{¿Lead con ruta vigente?}
  K -- No --> L[Crear oportunidad y 10 pasos]
  K -- Sí --> M{¿Evento anterior al vigente?}
  M -- Sí --> I
  M -- No --> N[Detener plan anterior y crear el nuevo]
```

## Ruta A: llamada agendada sin respuesta

```mermaid
flowchart TD
  A([Inicio: llamada sin respuesta]) --> B[Asignar al setter]
  B --> C[Crear 10 pasos: video, foto, audio]
  C --> D[Esperar la fecha del paso]
  D --> E{¿Hay pago o cambio de ruta?}
  E -- Sí --> F([Parada: pasos pendientes DETENIDOS])
  E -- No --> G[Simular envío: una fila de salida]
  G --> H{¿Quedan pasos?}
  H -- Sí --> D
  H -- No --> I([Fin del ciclo])
```

## Ruta B: inasistencia al Zoom

```mermaid
flowchart TD
  A([Inicio: no asistió al Zoom]) --> B[Asignar al closer]
  B --> C[Crear 10 tareas manuales]
  C --> D[Esperar la fecha del paso]
  D --> E{¿Hay pago o cambio de ruta?}
  E -- Sí --> F([Parada: pasos pendientes DETENIDOS])
  E -- No --> G[El closer revisa el material]
  G --> H{¿Lo aprueba?}
  H -- No --> G
  H -- Sí --> I[El closer envía: una fila de salida]
  I --> J{¿Quedan pasos?}
  J -- Sí --> D
  J -- No --> K([Fin del ciclo])
```

## Ruta C: asistió al Zoom y aún no separó

```mermaid
flowchart TD
  A([Inicio: asistió y no separó]) --> B[Asignar al closer]
  B --> C[Crear 10 pasos: video, foto, audio]
  C --> D[Esperar la fecha del paso]
  D --> E{¿Hay pago o cambio de ruta?}
  E -- Sí --> F([Parada: pasos pendientes DETENIDOS])
  E -- No --> G[Simular envío: una fila de salida]
  G --> H{¿Quedan pasos?}
  H -- Sí --> D
  H -- No --> I([Fin del ciclo])
```
