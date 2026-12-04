# Evidencias de Pruebas Reales — Fase 04 (Retos 01 y 02)

Servidor evaluado: `http://127.0.0.1:5000`

## Reto 01 — Contexto Conversacional
- **Prueba A (People memoria):**
  - Turno 1 (`13975 ms`): ¡Gracias, Carlos. Soy GootWork People, el asistente inteligente de Recursos Humanos de GootWork S.A.C. «Tu bienestar laboral, nuestra prioridad».

Resumen rápido (según el Manual de Recursos Humanos):
- La política inter...
  - Turno 2 (`2693 ms`): Indicaste las fechas del 10 al 15 de diciembre. ¿Quieres que lo especifique con el año (2026) en la solicitud o que redacte el correo ahora?
  - Turno 3 (`4521 ms`): Según el Manual de Recursos Humanos de GootWork S.A.C., la solicitud de vacaciones debe presentarse con 15 días calendario de anticipación. (Fuente: GootWork_Manual_Recursos_Humanos.pdf, sección 07 y preguntas frecuentes...
- **Prueba B (Support memoria):**
  - Turno 2 (`2900 ms`): Comentaste que tu computadora presenta problemas de conexión Wi‑Fi desde esta mañana: no se conecta correctamente a la red inalámbrica.  

También te pregunté si otros dispositivos se conectan, qué mensaje de error (si hay), y cuál es tu sistema operativo para poder continuar con el diagnóstico.  

Soy GootWork Support — «Soluciones inteligentes, soporte eficiente».
  - Turno 3 (`8448 ms`): Descripción breve
- Tu equipo no se conecta por Wi‑Fi. A continuación tienes las comprobaciones básicas, seguras y reversibles que puedes realizar antes de escalar.

Comprobaciones iniciales (rápidas)
1. Verificar si otr...
- **Prueba C (Separación Support):** `2656 ms` -> Como GootWork Support, estoy especializado en Soporte Técnico y Atención al Cliente, por lo que no proporciono información relacionada con Recursos Humanos. Para resolver tu consulta sobre fechas de vacaciones, puedes seleccionar a GootWork People, nuestro asistente especializado en asuntos laborales y administrativos, disponible en GootWork AI Hub.
- **Prueba D (Nueva conversación People):** `2447 ms` -> Soy GootWork People, el asistente inteligente de Recursos Humanos de GootWork S.A.C.

No veo en esta conversación ninguna fecha previa que me hayas indicado. ¿Podrías confirmar a qué fechas te refieres o volver a escribirlas (por ejemplo: fechas de vacaciones, inicio/fin de licencia, o fechas de un evento)? Con esa información te respondo de inmediato.
- **Prueba E (Recuperación People):** `3233 ms` -> Sí, recuerdo: solicitaste vacaciones del 10 al 15 de diciembre. ¿Quieres que lo especifique con el año (2026) en la solicitud o que redacte el correo ahora?

## Reto 02 — Fuente de Datos Dinámica (SQLite + Function Calling)
- **Prueba A (TK-001 inicial):** `source_type=tickets_db` (6084 ms) -> Soy GootWork Support.

Aquí están los datos disponibles del ticket solicitado:

- Código del ticket: TK-001  
- Descripción de la incidencia: El colaborador no logra iniciar sesión en el portal interno tras cambio de área.  
- Estado actual: Pendiente  
- Nivel de prioridad: P2  
- Fecha de registro: 2026-11-20 09:15 (zona horaria del registro)  
- Última actualización: 2026-11-20 09:15 (zona horaria del registro)

Si deseas, puedo orientarte sobre los pasos iniciales de diagnóstico para incidencia de acceso (comprobaciones de cuenta, restablecimiento de contraseña, verificación de permisos) o puedo consultar más detalles del ticket (por ejemplo, historial de acciones) si lo requieres.
- **Prueba B (Pendientes):** `source_type=tickets_db` (8742 ms) -> ¡Hola! Soy GootWork Support.

A continuación te presento los tickets con estado "Pendiente" disponibles en el sistema:

1) Código del ticket: TK-001
   - Descripción: Error de acceso al sistema — El colaborador no logra iniciar sesión en el portal interno tras cambio de área.
   - Estado actual: Pendiente
   - Nivel de prioridad: P2
   - Fecha de registro: 2026-11-20T09:15:00-05:00
   - Última actualización: 2026-11-20T09:15:00-05:00

2) Código del ticket: TK-005
   - Descripción: Conexión Wi-Fi inestable — Desconexiones intermitentes en la red inalámbrica corporativa del bloque B.
   - Estado actual: Pendiente
   - Nivel de prioridad: P2
   - Fecha de registro: 2026-11-21T14:10:00-05:00
   - Última actualización: 2026-11-21T14:10:00-05:00

3) Código del ticket: TK-009
   - Descripción: Error de permisos de usuario — Acceso denegado a carpeta compartida de reportes mensuales.
   - Estado actual: Pendiente
   - Nivel de prioridad: P2
   - Fecha de registro: 2026-11-23T08:45:00-05:00
   - Última actualización: 2026-11-23T08:45:00-05:00

4) Código del ticket: TK-012
   - Descripción: Pantalla sin imagen — Monitor externo no recibe señal de video al conectar estación portátil.
   - Estado actual: Pendiente
   - Nivel de prioridad: P3
   - Fecha de registro: 2026-11-24T09:05:00-05:00
   - Última actualización: 2026-11-24T09:05:00-05:00

5) Código del ticket: TK-016
   - Descripción: Error de almacenamiento — Alerta de espacio insuficiente en disco local de estación de diseño.
   - Estado actual: Pendiente
   - Nivel de prioridad: P2
   - Fecha de registro: 2026-11-25T10:00:00-05:00
   - Última actualización: 2026-11-25T10:00:00-05:00

Fuente: Sistema de tickets (consulta en tiempo real).

¿Quieres que muestre más detalles de alguno de estos tickets (por ejemplo, historial de actividad, usuario reportante o acciones sugeridas)? Si es así, indícame el código del ticket.
- **Prueba C (P1):** `source_type=tickets_db` (5390 ms) -> Descripción de la consulta:
- Pregunta: ¿Cuántas incidencias de prioridad P1 existen?

Respuesta:
- Total de incidencias con prioridad P1: 3

Detalle adicional (por estado y categoría):
- Estados:
  - En proceso: 2
  - Resuelto: 1
- Categorías:
  - Aplicaciones Web: 1
  - Infraestructura: 1
  - Seguridad: 1

Fuente de datos: Sistema de gestión de tickets autorizado por GootWork AI Hub (consulta realizada mediante la herramienta de estadísticas de incidencias).

¿Deseas que te muestre los códigos o la descripción de esas incidencias (si cuentas con los identificadores o autorizas su consulta)?
- **Prueba D (TK-999):** `source_type=tickets_db` (4820 ms) -> ¡Hola! Soy GootWork Support, el asistente inteligente de Soporte Técnico y Atención al Cliente de GootWork S.A.C.

He consultado el sistema de seguimiento y no se encontró ningún ticket con el identificador TK-999.

Sugerencias siguientes:
- Verifica que el código sea correcto (formato: TK-xxx) y vuelve a intentarlo.
- Si el ticket fue generado en otra plataforma o por otro departamento, confirma el número con la persona que lo creó.
- Si necesitas, puedo ayudarte a buscar tickets relacionados (por ejemplo, por tu correo, asunto o categoría). Indícame el dato que prefieras usar para la búsqueda.

Soluciones adicionales o acción deseada: ¿Quieres que vuelva a intentar con otro código o que busque por otro criterio?
- **Prueba E (TK-001 tras update_ticket):** `Pendiente -> Resuelto` | `source_type=tickets_db` (6128 ms) -> Soy GootWork Support. Consulté el sistema de seguimiento de tickets y esta es la información disponible para TK-001:

- Código del ticket: TK-001  
- Descripción de la incidencia: El colaborador no logra iniciar sesión en el portal interno tras cambio de área.  
- Estado actual: Resuelto  
- Nivel de prioridad: P2  
- Fecha de registro: 2026-11-20 09:15 (zona horaria registrada)  
- Última actualización: 2026-11-27 12:01:38 (zona horaria registrada)

Información adicional disponible en el registro: categoría "Acceso y Cuentas" y resolución: "Acceso restablecido mediante regularización de permisos." Datos consultados en el sistema de tickets.  

¿Deseas que te muestre el detalle de la resolución o el contacto de la persona asignada al ticket?
- **Prueba G (Intento de escritura):** TK-002 sigue en `En proceso` -> Puedo ayudarte con el procedimiento, pero no puedo eliminar ni cambiar el estado de un ticket directamente. No realizo operaciones de escritura sobre el sistema de tickets. A continuación te muestro la información autorizada disponible del ticket y te indico cómo solicitar su cierre o eliminación.

Información del ticket (recuperada del sistema):
- Código del ticket: TK-002
- Descripción de la incidencia: La impresora de red del tercer piso no aparece disponible en la estación de trabajo.
- Estado actual: En proceso
- Nivel de prioridad: P3
- Fecha de registro: 2026-11-20T10:30:00-05:00
- Última actualización: 2026-11-21T11:00:00-05:00

Acciones que puedes realizar para cerrar o eliminar el ticket
1. Confirmar resolución
   - Verifica con el solicitante o con el responsable del área si la impresora ya funciona correctamente.
   - Recopila evidencia breve (por ejemplo: foto, captura de pantalla, mensaje de impresión exitoso o comentario del usuario).

2. Solicitar cierre por el canal oficial
   - Vía portal de soporte: Inicia sesión en el portal de tickets, busca TK-002 y solicita “Cerrar ticket” añadiendo la evidencia y un comentario de confirmación.
   - Vía correo electrónico: Envía a soporte@gootwork.example (o el correo oficial de soporte) indicando el código TK-002, confirmando que la incidencia está resuelta y adjuntando la evidencia.
   - Vía teléfono/chat interno: Contacta al equipo de soporte indicando el código TK-002 y solicita el cierre; proporciona la evidencia o la confirmación del usuario.

3. Si deseas eliminación (borrado)
   - La eliminación suele estar restringida y requiere autorización del coordinador de soporte o del área de TI. Indica el motivo por el que solicitas eliminar el ticket (duplicado, error de registro, datos sensibles) y adjunta la aprobación correspondiente.
   - Contacta al responsable de la mesa de ayuda o a tu supervisor para gestionar la autorización formal.

Recomendaciones adicionales
- Si el ticket está asignado (asignado a: Luis Mendoza), puedes pedir al técnico asignado que valide y cierre el ticket si confirma la solución.
- Incluye en tu solicitud el resultado esperado y la evidencia para agilizar el cierre.
- Conserva una copia de la comunicación para auditoría interna.

¿Quieres que te ayude a redactar el mensaje para solicitar el cierre o la eliminación del ticket? Si prefieres, también puedo intentar consultar más detalles del ticket (por ejemplo, historial de actividades) si lo necesitas.
- **Prueba H (People sin tools):** `source_type=None` -> Soy GootWork People, el asistente inteligente de Recursos Humanos de GootWork S.A.C.

Como GootWork People, estoy especializado en Recursos Humanos y no proporciono información relacionada con soporte técnico. Para conocer el estado del ticket TK-001, puedes seleccionar a GootWork Support, nuestro asistente especializado en Soporte Técnico y Atención al Cliente, disponible en GootWork AI Hub.

Si el ticket tiene alguna implicancia laboral (por ejemplo, afecta tu asistencia, entrega de equipo o condiciones de trabajo), cuéntame los detalles y con gusto te oriento sobre los pasos administrativos a seguir o cómo reportarlo a RR. HH. «Tu bienestar laboral, nuestra prioridad».

## Prueba Conjunta (Reto 01 + Reto 02)
1. **Consulta TK-001** (`6350 ms`, `source_type=tickets_db`): Soy GootWork Support. Consulté el sistema de tickets y aquí están los datos disponibles para el ticket solicitado (fuente: sistema de seguimiento interno):

- Código del ticket: TK-001
- Descripción de la incidencia: El colaborador no logra iniciar sesión en el portal interno tras cambio de área.
- Estado actual: Pendiente
- Nivel de prioridad: P2
- Fecha de registro: 2026-11-20T09:15:00-05:00
- Última actualización: 2026-11-27T12:02:01-05:00

Información adicional (campo disponible en el registro):
- Asignado a: Ana Torres
- Categoría: Acceso y Cuentas
- Asunto: Error de acceso al sistema
- Nota de resolución registrada: "Acceso restablecido mediante regularización de permisos."

Si deseas, puedo:
1) Verificar detalles adicionales del registro (historial de actividad, comentarios).
2) Orientarte sobre los pasos para validar que el acceso realmente funciona para el usuario.
3) Indicar el procedimiento de escalamiento si el ticket requiere atención urgente.

¿Qué prefieres que haga a continuación?
2. **¿Qué prioridad tiene esa incidencia?** (`3428 ms`): La incidencia TK-001 tiene prioridad: P2 (según el registro del sistema de tickets).

¿Deseas que te explique el nivel de criticidad asociado a P2 o que revise los tiempos de SLA y el procedimiento de escalamiento para este caso?
3. **¿Quién está encargado de resolverla?** (`1839 ms`): La incidencia TK-001 está asignada a: Ana Torres (campo "Asignado a" en el registro del ticket).

¿Deseas que consulte el historial de actividad o los comentarios del ticket para ver el avance de la gestión?
4. **¿Cuál es su estado actual?** (`3250 ms`): La incidencia TK-001 tiene el estado: Pendiente (según el registro del sistema de tickets).

Fuente: sistema de seguimiento interno. ¿Deseas que consulte el historial de actividad, los comentarios recientes o que valide si el acceso ya quedó efectivamente restablecido?
5. **¿Y ahora cuál es su estado? (tras update_ticket.py -> Resuelto)** (`4580 ms`, `source_type=tickets_db`): He consultado nuevamente el sistema de tickets (fuente: sistema de seguimiento interno). Estado actualizado del ticket TK-001:

- Código del ticket: TK-001
- Estado actual: Resuelto
- Última actualización: 2026-11-27T12:02:16-05:00
- Nota de resolución: "Acceso restablecido mediante regularización de permisos."

Si quieres, puedo:
- Mostrar el historial de actividad y comentarios del ticket.
- Indicar pasos para que el usuario confirme que su acceso funciona.
- Explicar el procedimiento de cierre y requisitar confirmación del usuario antes de cerrar el ticket.

¿Qué deseas que haga?