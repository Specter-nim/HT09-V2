# Reto 01 — Contexto Conversacional en GootWork AI Hub

## 1. Problemática

En las fases iniciales, el historial visual existía únicamente en la memoria del navegador (`static/script.js`). Cada consulta enviada a `POST /api/chat` invocaba a Microsoft Foundry de forma *stateless*, sin encadenar turnos anteriores. Por ello, aunque el usuario viera los mensajes previos en pantalla, los agentes no recordaban la conversación.

## 2. Análisis del backend anterior

El backend Flask anterior recibía `{ "agent", "message" }` y llamaba a `FoundryService.ask_agent(agent_key, prompt)` sin un identificador de conversación ni referencia al turno previo.

## 3. Mecanismo de contexto seleccionado y justificación técnica

Se seleccionó el encadenamiento nativo mediante **`previous_response_id`** de la **Responses API** (`openai==3.60.0` sobre `azure-ai-projects==2.11.0`) combinado con `extra_body={"agent_reference": ...}`.

**Justificación:**
- Es nativo en la Responses API de Microsoft Foundry y compatible simultáneamente con `agent_reference`, `File Search` (PDFs) y `Function Calling` (`function_call` / `function_call_output`).
- No requiere reconstruir arreglos manuales de historial ni alterar las instrucciones originales o documentos PDF de los agentes.
- Permite aislar el `response_id` remoto en el backend, exponiendo al navegador únicamente un identificador opaco local (`conv_...`).

## 4. Código implementado y modificado

- [services/conversation_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/conversation_service.py): gestor en memoria de `ConversationRecord` con TTL (`3600 s`), límite de capacidad (`500` conversaciones), validación de pertenencia por `agent_key` y `session_id`, y bloqueo de concurrencia (`409 CONVERSATION_BUSY`).
- [services/foundry_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/foundry_service.py): soporte de `previous_response_id` en `ask_agent(...)`.
- [app.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/app.py): soporte de `conversation_id` en `POST /api/chat`, aislamiento por sesión (`gootwork_sid` cookie `HttpOnly` + cabecera `X-Session-ID` por pestaña), y endpoints `DELETE /api/conversations/<id>` y `DELETE /api/conversations`.
- [static/script.js](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/static/script.js): asociación de cada conversación visual en memoria con su `backendConversationId` y envío de `X-Session-ID`.

## 5. Pruebas reales ejecutadas

Documentadas en [docs/evidencias/resultados_pruebas_reales.md](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/docs/evidencias/resultados_pruebas_reales.md):
- **Prueba A (Memoria `GootWorkPeople`):** recordó las fechas *"del 10 al 15 de diciembre"* (`2693 ms`) y consultó el manual de RR. HH. en el turno 3.
- **Prueba B (Memoria `GootWorkSupport`):** recordó el problema de conexión Wi-Fi (`2900 ms`) y orientó con comprobaciones coherentes.
- **Prueba C (Separación de agentes):** `GootWorkSupport` no accedió al contexto de `GootWorkPeople` y derivó a RR. HH.
- **Prueba D (Nueva conversación):** al iniciar conversación nueva, `GootWorkPeople` confirmó no tener fechas previas.
- **Prueba E (Recuperación):** al volver a `conv_people`, recordó *"del 10 al 15 de diciembre"*.

## 6. Limitaciones

- Los contextos locales en memoria expiran tras `3600 s` de inactividad o al reiniciar el servidor Flask.
- Microsoft Foundry conserva las respuestas remotas según sus propias políticas de retención; borrar el historial local elimina la referencia en Flask y en el navegador, pero no garantiza el borrado remoto en Azure.

