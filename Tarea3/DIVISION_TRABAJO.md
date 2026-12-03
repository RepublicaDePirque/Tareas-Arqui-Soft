# Tarea 3 – División del trabajo (A, B, C)

Evaluación de la arquitectura actual del sistema de alerta temprana de sismos (Figura 1 del enunciado).
El trabajo es **secuencial**: cada integrante parte desde la entrega del anterior.

**Restricción general:** no hacer supuestos más allá de lo que muestra el diagrama de despliegue (Figura 1) ni lo que dice el enunciado.

**Concerns de los stakeholders (base de toda la evaluación):**
- C1. Sistema *safety-critical*.
- C2. Uptime steady-state de 99.9997 % (~4 h de caída por millón de horas, sin contar mantenimiento).
- C3. Alta escalabilidad y tolerancia a fallos.
- C4. Resistencia a ataques externos e internos.

**Ponderación de la entrega:** ADRs 30 % · Decisiones adecuadas/riesgosas 30 % · Puntos de sensibilidad 20 % · Propuestas mejoradas 20 %.

```
A (ADRs + requisitos)  ──►  B (riesgos y sensibilidad)  ──►  C (propuestas + informe final)
```

---

## Integrante A – Levantamiento de decisiones (ADRs)

**Objetivo:** dejar documentado el "estado actual" de la arquitectura. Es la base de todo lo que hacen B y C.

**Tareas**
1. Leer el enunciado y la Figura 1; listar los elementos del diagrama:
   - Nodos: Warning Center (2 apariciones: publisher/messaging/datos), 5 Regional Nodes (Arica, Coquimbo, Valparaíso, Concepción, Punta Arenas).
   - Componentes: Notificador de Sismos (publisher), Messaging System, Datos Sismos (`http_endpoint`), 5 subscribers.
   - Relaciones `<<use>>`.
2. Derivar los **requisitos** a partir de los 4 concerns (C1–C4), de forma medible cuando se pueda (ej. 99.9997 % → ~4 h/10⁶ h). Numerarlos (R1, R2, …) para que B y C los referencien.
3. Levantar las **decisiones arquitectónicas actuales** y escribir un ADR por cada una (formato: Título, Estado, Contexto, Decisión, Consecuencias). Decisiones sugeridas a revisar (solo las que se desprenden del diagrama/enunciado):
   - Estilo de comunicación publish/subscribe mediante un Messaging System.
   - Publisher con evento de mínima información (notificación "liviana").
   - Subscribers piden el detalle por HTTP a Datos Sismos (patrón *notify + fetch*).
   - Filtrado en el subscriber (interés = distancia < 500 km a su ubicación).
   - Un único Notificador de Sismos (publisher) y un único Messaging System.
   - Un único servicio http (Datos Sismos) para el detalle.
   - Publisher, Messaging System y Datos Sismos desplegados en el mismo lugar (Warning Center).
   - Un subscriber por nodo regional (5 nodos, uno por ciudad).
   - Subscribers acoplados a Datos Sismos vía `<<use>>`.
   - Datos Sismos como endpoint HTTP (sin que el diagrama indique seguridad, réplicas ni balanceo).
4. Numerar los ADRs (ADR-01, ADR-02, …) para que B y C los referencien.

**Entregable de A (insumo para B):**
- Sección "Requisitos derivados de los concerns" (R1…Rn).
- Sección "ADRs de la arquitectura actual" (ADR-01…ADR-n).
- (Opcional) tabla resumen ADR ↔ concern que afecta.

---

## Integrante B – Análisis de decisiones: adecuadas, riesgosas y sensibilidad

**Objetivo:** evaluar cada ADR de A contra los requisitos y encontrar los puntos de riesgo y de sensibilidad.

**Depende de:** ADRs y requisitos de A.

**Tareas**
1. **Clasificar cada ADR** como *adecuada* o *riesgosa* respecto a cada requisito (R1…Rn), con **justificación** explícita (30 % de la nota). Hacer una matriz ADR × requisito (apoya / no apoya / neutral).
   - Las decisiones que no apoyan un requisito se marcan como **puntos de riesgo**.
   - Considerar, sin salirse del diagrama: single point of failure (publisher, messaging, Datos Sismos), centralización en un único Warning Center, falta de redundancia, escalabilidad del servicio http ante muchos subscribers, seguridad del canal/endpoint, amenazas internas (nodos regionales, operadores), disponibilidad frente al 99.9997 %, etc.
   - Incluir también las decisiones **adecuadas** con su justificación (ej. pub/sub desacopla productor y consumidores, evento liviano reduce carga del bus, filtrado local en el subscriber).
2. **Identificar puntos de sensibilidad** (20 % de la nota): decisiones/parámetros cuyo cambio afecta fuertemente un atributo de calidad. Para cada uno indicar qué atributo afecta y por qué. Ejemplos a evaluar:
   - Umbral de 500 km y dónde se aplica el filtro (en el subscriber).
   - Tamaño del evento "mínimo" vs. frecuencia de consultas al servicio http.
   - Número de subscribers que consultan Datos Sismos simultáneamente tras un sismo grande.
   - Ubicación común (Warning Center) de publisher, messaging y datos.
3. (Opcional) Diferenciar puntos de sensibilidad de *trade-offs* (los que afectan a más de un atributo en direcciones opuestas).

**Entregable de B (insumo para C):**
- Sección "Evaluación de decisiones" (matriz + justificaciones, adecuadas vs. riesgosas).
- Sección "Puntos de riesgo" (lista priorizada, referenciando ADR-xx y R-x).
- Sección "Puntos de sensibilidad".

---

## Integrante C – Propuestas mejoradas e informe final

**Objetivo:** proponer decisiones mejoradas que resuelvan los riesgos de B, y armar el informe PDF y README finales.

**Depende de:** ADRs de A y riesgos/sensibilidad de B.

**Tareas**
1. **Proponer decisiones mejoradas** (20 % de la nota), una por cada punto de riesgo relevante de B (se permite obsoletar decisiones actuales). Para cada una: qué ADR reemplaza/modifica, qué riesgo mitiga, qué requisito (R-x) ayuda a cumplir y qué consecuencias/trade-offs introduce. Escribirlas como ADRs nuevos (ADR-M1, ADR-M2, …). Áreas a cubrir:
   - Alta disponibilidad / tolerancia a fallos (redundancia del publisher, del Messaging System y de Datos Sismos; eliminar SPOFs; despliegue en más de un sitio).
   - Escalabilidad (réplicas/balanceo del servicio http, cacheo o distribución del detalle, particionado de tópicos).
   - Seguridad frente a ataques externos e internos (autenticación/autorización, cifrado en tránsito, mínimo privilegio, auditoría, integridad del evento).
   - Aspectos safety-critical (garantías de entrega, monitoreo, degradación controlada).
2. Verificar que las propuestas **cubran todos los puntos de riesgo** de B y que no rompan los puntos de sensibilidad identificados (indicar cómo se mitigan).
3. (Opcional) Dibujar un diagrama de despliegue propuesto (en el mismo estilo UML de la Figura 1).
4. **Armar el informe final en PDF** uniendo las secciones de A, B y C con una introducción y conclusiones breves ("breve informe").
5. **Actualizar el README del repositorio** con el nombre y rol de cada integrante (requisito de la entrega) y subir el PDF a Aula.

**Entregable de C:**
- Sección "Decisiones mejoradas" (ADR-M1…ADR-Mn) + diagrama propuesto.
- Informe PDF final.
- README con nombres y roles.

---

## Resumen de dependencias

| Orden | Integrante | Recibe de | Entrega a | Cubre (ponderación) |
|-------|-----------|-----------|-----------|---------------------|
| 1 | A | Enunciado + Figura 1 | B | ADRs (30 %) |
| 2 | B | ADRs y requisitos de A | C | Adecuadas/riesgosas (30 %) + Sensibilidad (20 %) |
| 3 | C | Todo lo anterior | Aula (PDF) | Propuestas mejoradas (20 %) + informe y README |
