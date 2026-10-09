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

## Filtrado en el cliente vs. ruteo en el broker (Integrante C)

- **Se gana:** cada subscriber es autónomo y usa el mismo código para cualquier ciudad;
  cambiar el radio de 500 km o agregar una ciudad no toca el broker ni el publisher.
- **Se pierde:** cada subscriber recibe y descarta eventos que no le interesan (en el
  escenario de Antofagasta, los 5 reciben el mensaje y ninguno llama al API).
- **¿Importa aquí?** No: con 5 subscribers y mensajes de ~100 bytes el costo es
  despreciable, y el filtro evita acoplar el broker a la geografía. Con cientos de
  comunas convendría un topic exchange por macrozona.

## Back of the Envelope (Integrante C)

No se calcula; así se calcularía:

1. **Frecuencia de eventos:** del catálogo histórico del CSN, sismos por día en Chile en
   promedio y en el peor caso (réplicas tras un sismo grande, donde la ley de
   Gutenberg-Richter da muchos eventos de magnitud baja por cada uno grande).
2. **Mensajes en el broker:** eventos/s × 5 subscribers (fanout) × tamaño del evento
   mínimo (~100 bytes).
3. **Peticiones al API:** eventos/s × fracción de subscribers a menos de 500 km. Esa
   fracción sale de la geografía: cuántos epicentros caen dentro de los círculos de 500 km
   de cada ciudad (la zona central cubre Coquimbo, Valparaíso y Concepción a la vez; Punta
   Arenas casi no se activa).
4. **Ancho de banda del API:** peticiones/s en el peak × tamaño de la respuesta de detalle
   (~300 bytes).
5. **Conclusión esperada:** comparar ese peak con lo que soporta un RabbitMQ y una
   instancia de FastAPI (miles de msg/s y peticiones/s por nodo). Si el peak es órdenes de
   magnitud menor, la arquitectura simple (un broker, una API) se justifica. Comparando
   contra enviar el detalle completo en cada evento a los 5 subscribers, se ahorran los
   bytes del detalle para todos los que no están interesados.
