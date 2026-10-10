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

## Filtrado en el cliente y Back of the Envelope (Integrante C)

### Filtro de distancia en el subscriber vs. en el broker

- **Se gana:** el filtro vive en un solo código (`subscriber/geo.py`) y cada instancia se
  configura con `CIUDAD`, `LAT` y `LON`. Cambiar el radio de 500 km o agregar una ciudad
  es tocar una constante o levantar otra instancia, sin modificar el publisher, el
  exchange ni las colas. Además el evento mínimo (`id`, `latitud`, `longitud`) ya trae lo
  necesario para decidir, así que no hace falta que el broker conozca la geografía.
- **Se pierde:** cada subscriber recibe y evalúa eventos que descarta. En la prueba de los
  5 escenarios, de las 25 combinaciones evento-subscriber solo 9 resultaron de interés
  (6 con detalle y 3 con el id inexistente, que dieron 404); las otras 16 se descartaron
  tras calcular la distancia, sin llamar al API. El cálculo es una fórmula de unos pocos
  senos y cosenos, y el costo de red es un mensaje de ~100 bytes por subscriber.
- **¿Importa aquí?** No: con 5 subscribers el trabajo descartado es despreciable, y es
  justo el que evita que el API reciba peticiones inútiles (el filtro protege al API, no
  al broker). Importaría con cientos de comunas, donde conviene un topic exchange por
  macrozona para que cada cola reciba solo candidatos, manteniendo igual el filtro fino de
  distancia en el subscriber.

### Qué hace el subscriber cuando el API falla

- **Decisión:** ante un error de red o un 5xx hace 3 intentos con espera creciente (1, 2 y
  3 s); si siguen fallando registra el error y hace ack, descartando ese detalle. Ante un
  404 registra el error y hace ack sin reintentar, porque el id no va a aparecer. Un
  mensaje mal formado también se registra y se descarta.
- **Se gana:** la cola no se bloquea. Si no hiciera ack, RabbitMQ reentregaría el mismo
  mensaje de inmediato y un API caído dejaría al subscriber en un ciclo sin avanzar,
  atrasando los eventos siguientes.
- **Se pierde:** el detalle de ese sismo (la magnitud, hora, etc.). El aviso sí llegó,
  porque el subscriber sabe que hubo un sismo a menos de 500 km, pero queda registrado solo
  en el log.
- **¿Importa aquí?** Es tolerable para la tarea, porque el detalle es complementario y el
  evento mínimo ya cumple la función de aviso. En un sistema real convendría reencolar el
  mensaje (nack con una cola de reintentos con espera, o dead-letter) para no perder el
  detalle, y alertar si la API lleva mucho tiempo caída.

### Back of the Envelope

No se calcula; así se calcularía con lo que se sabe del fenómeno:

1. **Frecuencia de eventos.** Del catálogo histórico del CSN (sismologia.cl) se obtiene
   cuántos sismos por día se registran en Chile, en promedio y en el peor caso. El peor
   caso es la secuencia de réplicas tras un sismo grande: la ley de Gutenberg-Richter dice
   que hay muchos más eventos pequeños que grandes, y las réplicas se concentran en los días
   siguientes. Se usan dos números: eventos por segundo promedio y eventos por segundo en
   el peak.
2. **Mensajes en el broker.** Eventos por segundo × 5 subscribers (el fanout copia el
   evento a cada cola) × tamaño del evento mínimo (~100 bytes, con `id`, `latitud` y
   `longitud`). Esto da mensajes por segundo y bytes por segundo que deben compararse con lo
   que soporta un RabbitMQ, que es del orden de miles de mensajes por segundo en un nodo
   simple.
3. **Peticiones al API.** Eventos por segundo × la fracción de subscribers que quedan a
   menos de 500 km. Esa fracción sale de la geografía: se superponen los círculos de 500 km
   de las 5 ciudades con la distribución de epicentros del catálogo. La zona central cubre
   a varias ciudades a la vez (Valparaíso, Coquimbo y Concepción), la costa norte a una, y
   Punta Arenas casi nunca se activa. En la prueba local, 9 de 25 combinaciones llegaron al
   API, lo que da una idea de la fracción, aunque esos escenarios se eligieron a propósito
   y no representan la distribución real.
4. **Ancho de banda del API.** Peticiones por segundo en el peak × tamaño de la respuesta de
   detalle (del orden de 300 bytes en JSON). Con pocas peticiones simultáneas, la carga es
   baja; el peor caso es una ráfaga en que varios subscribers piden el mismo `id` a la vez.
5. **Conclusión esperada.** Si el peak de mensajes y peticiones es varios órdenes de
   magnitud menor que la capacidad de un solo RabbitMQ y una sola instancia de FastAPI, la
   arquitectura simple (un broker y un API sin réplicas ni caché) se justifica para 5
   ciudades. El mismo cálculo permite comparar push vs. pull: el ahorro es el tamaño del
   detalle multiplicado por los subscribers que no están interesados (en la prueba, 16 de
   25 combinaciones), y crece con el número de subscribers. También indica en qué punto
   habría que pasar a un topic exchange por macrozona o a un caché delante del API.
