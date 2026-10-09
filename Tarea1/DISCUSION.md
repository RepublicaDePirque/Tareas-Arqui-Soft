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

_Pendiente — lo redacta quien implemente `api/`._

## Back of the Envelope y filtrado en el cliente vs. ruteo en el broker (Integrante C)

_Pendiente — lo redacta quien implemente `subscriber/`._
