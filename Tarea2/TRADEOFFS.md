# Discusión de trade-offs — Tarea 2 INF326

Escenario: la USM es la mandante y quiere acortar URLs propias (p. ej.
`usm.cl/informatica/postulaciones-a-postgrado/2025/magiste-en-ingenieria-informatica/` →
`usm.cl/eRgfR`). Las URLs cortas se publican en afiches, correos y redes sociales. El
tráfico es bajo o moderado la mayor parte del año, con picos en postulaciones, matrícula
y difusión de eventos.

## 1. Arquitectura 1: 302 + servicio Log por gRPC

**Beneficios**

- **Analítica completa:** el 302 es temporal y el navegador no lo guarda, así que cada visita
  llega al shortener y genera un evento *url hit* (timestamp + URL). La USM puede medir qué
  campaña de difusión funciona (por ejemplo, cuántas personas abrieron el enlace de
  postulaciones y cuándo).
- **Destino modificable:** como nadie cachea la redirección, se puede corregir o retirar el
  destino de una URL corta ya impresa (un afiche con un error, una página que cambió de ruta)
  y el cambio rige de inmediato.
- **Analítica desacoplada:** el evento se envía de forma asíncrona (`asyncio.create_task`,
  timeout de 2 s). Si Log está lento o caído, la redirección no se ve afectada.
  Cada componente tiene su propia BD, así que la analítica no compite con las redirecciones.

**Costos**

- **Más carga y latencia:** el servidor atiende todas las visitas, incluidas las repetidas del
  mismo usuario. En la práctica es un acceso por índice a SQLite, del orden de milisegundos.
- **Más piezas que operar:** un servicio gRPC, un contrato `.proto` y una segunda base.
  Hay más despliegue, monitoreo y puntos de falla.
- **Pérdida de eventos:** el envío es *fire-and-forget*. Mientras Log está caído, los hits
  se pierden (solo queda un warning). Para corregirlo haría falta un buffer o una cola
  persistente con reintentos, a cambio de más complejidad.
- **Sin protección ante abuso:** la v1 no tiene rate limiter ni caché, así que un pico o un
  bot recae entero sobre el shortener y sobre Log.
- **Datos de uso:** registrar visitas implica cuidar qué se guarda. Hoy solo se guardan el
  timestamp y la URL, sin IP ni identificadores, lo que mantiene bajo el riesgo de privacidad.

**¿Son de consideración para la USM?** Poco. Con el volumen de una universidad, el costo de
atender cada visita es despreciable, y perder eventos durante una caída de Log es aceptable
porque la analítica no es crítica. El costo real es operar un componente más.

## 2. Arquitectura 2: 301 + rate limiter + caché

**301 vs 302.** Con 301 el navegador cachea la redirección: la segunda visita del mismo
usuario ni siquiera llega al servidor, lo que reduce latencia y carga. A cambio:

- se pierde la analítica (no hay Log, y aunque lo hubiera, las visitas cacheadas no se ven);
- cambiar o borrar el destino de una URL corta ya entregada es difícil, porque los navegadores
  la recuerdan indefinidamente. Para la USM esto sí pesa: una URL de un afiche que apunte a
  una página de postulaciones de 2025 seguirá llevando ahí en los navegadores que la visitaron.

**Rate limiter (Controlar arribo de eventos).** Limita a 10 peticiones por minuto por IP y
responde `429` con `Retry-After`. Protege ante abuso, ante bots que recorren hashes y ante
picos de demanda. A cambio:

- **Falsos positivos por NAT:** puede rechazar a usuarios legítimos que comparten IP. Las
  redes de la universidad (laboratorios, Wi-Fi del campus) salen por pocas IPs públicas, y un
  límite de 10/min por IP es bajo para ese caso. Habría que subirlo, o identificar al cliente
  por `X-Forwarded-For` si hay un proxy.
- **No escala a varias réplicas:** el estado está en memoria del proceso, así que cada réplica
  cuenta por separado. Con N réplicas el límite efectivo es N veces el configurado, a menos
  que se use un store compartido (p. ej. Redis).

**Caché (Mantener múltiples copias de datos).** Es una LRU con TTL de `hash → long_url`
(1024 entradas, 300 s). Baja la latencia y las lecturas a la BD. A cambio:

- consume memoria;
- es local a cada proceso, así que no se comparte entre réplicas;
- puede servir datos obsoletos hasta el TTL si el destino se cambia por fuera del POST (el
  POST sí invalida la entrada).

Los 404 no se cachean. El hash es determinista, así que un hash que hoy no existe puede
existir tras el próximo POST. El costo de esas consultas lo acota el rate limiter.

**Interacción entre ambas cachés.** Con 301, las visitas repetidas las resuelve el navegador.
La caché del servidor ayuda sobre todo con clientes nuevos: muchos usuarios distintos que
abren el mismo enlace de un correo masivo. Ese es justo el patrón de la USM.

**¿Son de consideración para la USM?** El 301 sí: la USM pierde la capacidad de medir y de
corregir enlaces publicados. El rate limiter sí, por el NAT del campus, y requiere calibrar
el límite. La caché casi no tiene costo con este volumen.

## 3. Decisiones comunes a ambas arquitecturas

- **SQLite con id correlativo:** es simple, no necesita un servidor de BD y la transacción
  `BEGIN IMMEDIATE` garantiza ids únicos incluso entre procesos (está probado en
  `tests/test_comun.py`). A cambio, todo queda en un solo nodo: no escala horizontalmente
  (ver el bonus).
- **Hashes predecibles:** como el hash es `base62(id)` y los ids son correlativos, las URLs
  cortas se pueden enumerar (`eRgfR`, `eRgfS`, …), y cualquiera puede recorrerlas y descubrir
  qué URLs acortó la USM. Para enlaces públicos (difusión) no importa. Para enlaces internos
  sí importaría: habría que mezclar el id (p. ej. con una permutación o un cifrado de
  bloque pequeño) antes de codificarlo. En la v2 el rate limiter dificulta el recorrido.
- **Longitud del hash:** el id inicial 597652313 da hashes de 5 caracteres. Quedan
  318.480.519 URLs antes de pasar a 6 caracteres (62⁵ = 916.132.832), más que suficiente
  para la USM.
- **HTTPS autofirmado:** cumple el requisito de conexión segura, pero el navegador muestra
  una advertencia. En producción se usaría un certificado reconocido (p. ej. Let's Encrypt
  para `usm.cl`).

## 4. Resumen para la USM

| Criterio | Arquitectura 1 (302 + Log) | Arquitectura 2 (301 + rate limit + caché) |
|---|---|---|
| Analítica de visitas | Sí, cada visita genera un evento | No |
| Corregir el destino de un enlace publicado | Inmediato | Difícil: los navegadores guardan el 301 |
| Carga sobre el servidor | Todas las visitas | Solo la primera visita de cada navegador |
| Protección ante abuso y picos | No | Sí (429), con riesgo de bloquear el NAT del campus |
| Componentes que operar | Shortener, Log y 2 BD | Shortener y 1 BD |
| Tolerancia a fallas | Si Log cae, se pierden eventos pero se redirige igual | Un solo componente |

**Recomendación:** para la USM, la arquitectura 1 se ajusta mejor a la mayoría de los usos.
Los enlaces de difusión (postulaciones, eventos) cambian año a año y la analítica tiene
valor institucional. El volumen no justifica optimizar la carga con 301. La arquitectura 2
conviene para enlaces permanentes que nunca cambian (p. ej. el reglamento o el portal de
alumnos). Ambas tácticas de la v2 se pueden sumar a la v1 sin cambiar el 302: la caché
evita leer la BD y el rate limiter protege a Log de los picos.

## 5. Bonus: identificadores únicos en un ambiente distribuido

Hoy la unicidad depende de una sola BD que entrega el siguiente id. Con varios nodos
shortener escribiendo en paralelo, cada uno necesita generar ids sin chocar con los otros.
La base es que base62 es una biyección entre enteros y strings, así que **ids únicos
implican hashes únicos** (se verifica con 100.000 ids consecutivos en `tests/test_comun.py`).
El problema se reduce a que cada nodo genere identificadores que ningún otro nodo pueda
generar.

### Propuesta: identificador de máquina + id local (`ID_maquina-ID`)

Cada nodo shortener recibe un **identificador de máquina único** y mantiene su propio contador
local, igual que hoy (desde 597652313, de a 1, persistido en su BD). El hash se forma
concatenando ambas partes en base62 con un guion de separador:

```
hash = base62(ID_maquina) + "-" + base62(ID)
```

Por ejemplo, la máquina 3 con id 597652313 da `3-eRgfR`, y la máquina 5000 con el mismo id da
`1Ie-eRgfR`.

**Por qué los hashes son únicos:**

- Dentro de una máquina, el contador local nunca repite ids (es la misma garantía de
  `BEGIN IMMEDIATE` que ya tiene `SQLiteRepository`), y base62 es una biyección.
- Entre máquinas, el prefijo es distinto, así que dos hashes de máquinas diferentes nunca
  coinciden.
- El separador hace que cada hash se pueda partir de una sola forma: el alfabeto de base62 es
  `0-9A-Za-z`, así que `-` nunca aparece dentro de ninguna de las dos partes. Sin separador
  habría ambigüedad: máquina `1` con id `23` y máquina `12` con id `3` darían ambas `123`.
  Con separador son `1-23` y `12-3`.
- `-` es un carácter no reservado en URLs (RFC 3986), así que va en la ruta `/{hash}` sin
  codificar.

**Condiciones que hay que cumplir:**

1. **`ID_maquina` único:** se asigna una sola vez al dar de alta el nodo, por configuración
   (variable de entorno) o con un registro central (una tabla o etcd). Esta es la única
   coordinación entre nodos, y no está en el camino de cada petición.
2. **El contador local nunca retrocede:** se persiste en la BD del nodo (`MAX(id) + 1`). Si
   se perdiera la BD de un nodo, ese `ID_maquina` se retira y el nodo vuelve con uno nuevo.

**Ventajas:**

- No hay coordinador por petición ni por bloque. Cada nodo genera hashes de forma totalmente
  independiente, y un nodo puede seguir creando URLs aunque los demás estén caídos.
- Agregar nodos solo requiere un `ID_maquina` nuevo; no hay que renumerar nada.
- No depende del reloj, a diferencia de Snowflake.
- Los hashes siguen siendo cortos: 7 caracteres para hasta 62 máquinas (`3-eRgfR`) y 8 para
  hasta 3.844. Se mantiene el id inicial 597652313 del enunciado.
- El hash dice qué nodo lo generó, lo que sirve para enrutar el GET al nodo o shard dueño
  del registro.

**Desventajas:**

- La tupla deja de ser `<id, hash, long_url>` con un id entero: la clave pasa a ser compuesta,
  `<id_maquina, id, hash, long_url>`, con unicidad sobre `(id_maquina, id)`.
- El hash tiene 2 caracteres más que el actual (`eRgfR`).
- Una misma `long_url` acortada en dos nodos distintos recibe dos hashes distintos. No afecta
  la corrección, porque la unicidad que importa es la del hash. Si se quiere "misma URL ⇒
  mismo hash", las peticiones POST se enrutan por `hash(long_url)` a un nodo fijo, que aplica
  su índice único local sobre `long_url`.

Como red de seguridad se mantiene el **índice único sobre `hash`**: si por un error de
configuración dos nodos reciben el mismo `ID_maquina`, el INSERT falla en vez de sobrescribir
un registro.

### Alternativas consideradas

1. **Rangos asignados por nodo (ticket server / segmentos).** Un coordinador (una tabla en una
   BD central, o etcd/ZooKeeper) entrega bloques disjuntos de ids, por ejemplo
   `[597652313, 597653313)` al nodo A y el siguiente bloque al nodo B. La reserva es atómica
   (`UPDATE contador SET next = next + 1000 RETURNING next`).
   - Ventajas: el id sigue siendo un entero y los hashes quedan de 5–6 caracteres.
   - Desventajas: el coordinador se consulta cada vez que un nodo agota su bloque, así que debe
     estar altamente disponible. Si un nodo cae, se pierde el resto de su bloque (quedan huecos,
     no colisiones). La propuesta evita al coordinador a cambio de 2 caracteres más.
2. **Snowflake.** El id es un entero de 64 bits: 41 bits de timestamp en ms, 10 bits de id de
   nodo y 12 bits de secuencia por ms. Es la misma idea de la propuesta (un id de nodo más un
   contador), pero agrega el timestamp.
   - Ventajas: no hay coordinador y los ids quedan ordenados por tiempo.
   - Desventajas: hashes de ~11 caracteres, lo que va contra el propósito de un acortador. El
     generador depende del reloj: si retrocede (NTP), debe esperar o rechazar peticiones para
     no repetir ids.
3. **Secuencias intercaladas.** El nodo *k* de *N* usa ids `≡ k (mod N)` (como
   `auto_increment_increment`/`offset` de MySQL). Es simple y no necesita coordinador, pero
   *N* queda fijo: agregar nodos obliga a renumerar o a reservar holgura desde el inicio.
4. **Hash de la URL** (MD5/SHA truncado) o **UUID.** No hay coordinación, pero un hash
   truncado tiene colisiones probabilísticas que hay que detectar y resolver, y un UUID
   completo produce hashes de ~22 caracteres. Se descartan.
