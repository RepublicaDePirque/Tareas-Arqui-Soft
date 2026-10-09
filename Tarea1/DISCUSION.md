# Discusión — Tarea 1 INF326

## Trade-offs de mensajería (Integrante A)

### Exchange fanout vs. ruteo en el broker (topic por región)

- **Se gana:** cada subscriber decide su propio interés con el dato que ya tiene (lat/lon);
  el publisher no conoce la geografía ni la lista de ciudades, y agregar una ciudad nueva
  es solo agregar una cola, sin tocar el publisher ni el broker.
- **Se pierde:** todos los subscribers reciben todos los eventos, aunque la mayoría los
  descarte sin llamar al API.
- **¿Importa aquí?** No. Con 5 subscribers el tráfico extra es un mensaje de ~100 bytes
  replicado 5 veces, insignificante. Importaría con cientos de comunas, donde convendría
  un topic exchange ruteado por macrozona para no inundar de eventos irrelevantes a cada
  suscriptor.

### RabbitMQ como punto único de falla

- **Se gana:** un solo broker simplifica el despliegue; no hay que coordinar consenso ni
  replicación entre nodos.
- **Se pierde:** si RabbitMQ cae, ningún subscriber se entera de un sismo nuevo hasta que
  el broker vuelva.
- **¿Importa aquí?** Depende del uso. Para la tarea (entorno de prueba) no justifica la
  complejidad de un clúster con colas espejadas. En un sistema real de alerta de sismos
  sí importaría, porque el dominio es tiempo-sensible: se mitigaría con un clúster
  RabbitMQ de 3 nodos y quorum queues.

### Colas durables + mensajes persistentes + ack manual (garantía at-least-once)

- **Se gana:** un evento no se pierde si un subscriber está caído cuando se publica (cola
  durable) ni si el broker se reinicia (mensaje persistente); el ack manual asegura que el
  mensaje solo se descarta cuando el subscriber terminó de procesarlo.
- **Se pierde:** posibilidad de duplicados si el subscriber falla justo después de
  procesar pero antes de enviar el ack (RabbitMQ reentrega el mismo mensaje).
- **¿Importa aquí?** No es grave: procesar dos veces el mismo `id` de sismo es
  idempotente (el subscriber vuelve a pedir el mismo detalle al API, que responde lo
  mismo). Se prefiere at-least-once sobre at-most-once porque perder un aviso de sismo es
  peor que procesarlo dos veces.

## Trade-offs push vs. pull, carga sobre la API (Integrante B)

### Evento mínimo + pull vs. evento completo (push)

- **Se gana:** el mensaje lleva solo `id`, `latitud` y `longitud` (lo necesario para decidir
  interés), así que es pequeño y no repite datos que la mayoría de los subscribers descartará.
  Hay una sola fuente de verdad (la API): si el CSN revisa la magnitud o la profundidad, se
  corrige en un lugar y quien consulte después ve el dato actualizado, cosa imposible con
  mensajes ya entregados.
- **Se pierde:** un GET extra de latencia para los subscribers interesados y acoplamiento
  temporal: el detalle solo se obtiene si la API está arriba cuando el subscriber consulta.
- **¿Importa aquí?** Poco. El sistema es un aviso informativo por ciudad, no una alerta
  temprana de segundos; unas decenas de ms extra no cambian la utilidad. Si fuese alerta
  temprana, convendría incluir magnitud y hora en el evento (push) y dejar la API para el
  detalle complementario.

### Ráfaga sobre la API

- **Situación:** tras un sismo, todos los subscribers interesados piden el mismo `id` casi a
  la vez. Con 5 ciudades el máximo teórico son 5 peticiones simultáneas (3 en el caso de
  Valparaíso: Valparaíso, Coquimbo y Concepción), más reintentos si hay fallos. Crece con
  el número de subscribers, no con el de sismos.
- **Mitigación posible:** el detalle de un `id` no cambia entre consultas (la API es
  idempotente), por lo que es muy cacheable (caché HTTP o proxy delante de la API) y se
  puede escalar con réplicas sin estado.
- **¿Importa aquí?** No. 5 peticiones de un diccionario en memoria son irrelevantes para
  un solo proceso uvicorn. Importaría con cientos de subscribers o comunas, y ahí el caché
  por `id` sería la primera medida.

### API como punto único de falla

- **Situación:** si la API cae, los subscribers saben que hubo un sismo cercano pero no
  obtienen el detalle. El subscriber reintenta 3 veces y luego registra el error y descarta.
- **Opciones:** varias réplicas de la API detrás de un balanceador, y reintentos con backoff
  más largos (o reencolar el mensaje en lugar de descartarlo) para no perder el detalle.
- **¿Importa aquí?** Es tolerable para la tarea, porque el aviso ya llegó por el broker y
  solo falta el detalle. En un sistema real sí importaría, y se resolvería con réplicas.

### Decisión sobre los campos del detalle

Los campos se modelaron según el informe de cada sismo en sismologia.cl (referencia, hora
local, hora UTC, latitud, longitud, profundidad, magnitud y su tipo Ml/Mw/Mww). Se omitió
"agencia" porque el CSN no la publica como campo. Los datos del dataset son ficticios.

## Back of the Envelope y filtrado en el cliente vs. ruteo en el broker (Integrante C)

_Pendiente — lo redacta quien implemente `subscriber/`._
