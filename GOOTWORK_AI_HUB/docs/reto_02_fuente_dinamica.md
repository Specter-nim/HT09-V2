# Reto 02 — Fuente de Datos Dinámica con SQLite y Function Calling

## 1. Problemática empresarial

El manual de soporte técnico en PDF describe categorías, prioridades y procedimientos generales, pero los estados de incidencias, técnicos asignados y resoluciones cambian dinámicamente. `GootWorkSupport` necesita consultar una fuente de datos actualizada en tiempo real.

## 2. Diseño de base de datos y justificación de SQLite

- **Motor:** `sqlite3` de la biblioteca estándar de Python (sin servidor externo ni permisos de administrador, apto para entorno institucional y consultas SQL parametrizadas).
- **Archivo:** [data/gootwork_support.db](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/data/gootwork_support.db), esquema en [data/schema.sql](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/data/schema.sql).
- **Tabla `tickets`:** 10 columnas (`ticket_id`, `subject`, `description`, `category`, `priority`, `status`, `assigned_to`, `created_at`, `updated_at`, `resolution`) con restricciones `CHECK` para prioridades (`P1`–`P4`) y estados (`Pendiente`, `En proceso`, `En espera`, `Resuelto`, `Cerrado`, `Reabierto`), e índices en `status`, `priority` y `category`. Fechas en ISO 8601 (`-05:00`, América/Lima).
- **Registros iniciales:** 20 tickets ficticios (`TK-001` a `TK-020`) inicializados de forma idempotente mediante [scripts/init_db.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/scripts/init_db.py).

## 3. Configuración de herramientas en Microsoft Foundry

Con autorización explícita del usuario, se ejecutó [scripts/register_support_tools.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/scripts/register_support_tools.py) mediante `project_client.agents.create_version(...)`:

- **Versión anterior conservada:** `2` (`GootWorkSupport:2`)
- **Nueva versión creada:** `3` (`GootWorkSupport:3`)
- **Configuración conservada:** modelo `gpt-5-mini`, instrucciones originales y herramienta `mcp` (bases de conocimientos).
- **Herramientas agregadas (solo lectura):** `get_ticket`, `list_tickets` y `get_ticket_statistics`.
- `GootWorkPeople` no fue modificado ni tiene acceso a herramientas de tickets.

## 4. Arquitectura de integración y seguridad

1. [services/ticket_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/ticket_service.py) abre SQLite en modo de solo lectura (`?mode=ro`), valida parámetros con expresiones regulares/listas cerradas y ejecuta únicamente consultas parametrizadas (sin `execute_sql`).
2. [services/tool_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/tool_service.py) restringe la ejecución únicamente a `agent_key == "support"` y a la lista cerrada `{"get_ticket", "list_tickets", "get_ticket_statistics"}`.
3. [services/foundry_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/foundry_service.py) ejecuta el ciclo `function_call` -> `function_call_output` con `previous_response_id` hasta un máximo de 5 rondas y marca `used_dynamic_tools = True` para que el backend devuelva `source_type = "tickets_db"`.
4. [scripts/update_ticket.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/scripts/update_ticket.py) permite al operador local actualizar tickets mediante transacción segura sin exponer escritura al agente.

## 5. Evidencias reales (Reto 02 y Prueba Conjunta)

Verificadas contra `http://127.0.0.1:5000` en [docs/evidencias/resultados_pruebas_reales.md](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/docs/evidencias/resultados_pruebas_reales.md):
- **TK-001 inicial:** `Pendiente`, `P2`, asignado a `Ana Torres` (`source_type=tickets_db`, `6084 ms`).
- **Tickets pendientes:** `TK-001`, `TK-005`, `TK-009`, `TK-012`, `TK-016` (`8742 ms`).
- **Estadísticas P1:** `3` incidencias críticas (`5390 ms`).
- **TK-999:** informó que no se encontró el registro, sin inventar datos.
- **Actualización dinámica (`update_ticket.py`):** tras cambiar `TK-001` de `Pendiente` a `Resuelto`, una nueva consulta devolvió `Resuelto`.
- **Prueba conjunta (Reto 01 + Reto 02):** en una misma conversación sobre `TK-001`, `GootWorkSupport` respondió prioridad (`P2`), técnico (`Ana Torres`), estado (`Pendiente`) y, tras ejecutar `update_ticket.py`, consultó nuevamente SQLite para responder `Resuelto` (`4580 ms`). Posteriormente `TK-001` fue restaurado a `Pendiente`.
- **Restricciones:** `TK-002` permaneció intacto ante intento de eliminación/cierre; `GootWorkPeople` derivó a `GootWorkSupport` con `source_type=None`.

## 6. Limitaciones

- Base de datos SQLite local para demostración académica (20 registros ficticios).
- Operaciones de escritura restringidas exclusivamente al script administrativo local.

