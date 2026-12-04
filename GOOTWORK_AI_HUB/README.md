# GootWork AI Hub — Plataforma Empresarial de Asistencia Inteligente

Prototipo académico local para **GootWork S.A.C.** que integra un frontend empresarial (**HTML5, CSS3, JavaScript**), un backend **Flask**, contexto conversacional nativo (**Reto 01**) y consulta dinámica de tickets en **SQLite** mediante **Function Calling** (**Reto 02**) sobre **Microsoft Foundry**, autenticado con **Microsoft Entra ID** (`DeviceCodeCredential`), sin Azure CLI ni permisos de administrador.

## Estructura del proyecto

```text
laboratorio_foundry/
├── .venv/
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── app.py
├── data/
│   ├── schema.sql
│   └── gootwork_support.db
├── docs/
│   ├── arquitectura.md
│   ├── reto_01_contexto.md
│   ├── reto_02_fuente_dinamica.md
│   └── evidencias/
│       └── resultados_pruebas_reales.md
├── scripts/
│   ├── __init__.py
│   ├── init_db.py
│   ├── update_ticket.py
│   └── register_support_tools.py
├── services/
│   ├── __init__.py
│   ├── auth_service.py
│   ├── conversation_service.py
│   ├── foundry_service.py
│   ├── ticket_service.py
│   └── tool_service.py
├── static/
│   ├── index.html
│   ├── style.css
│   ├── markdown.js
│   ├── script.js
│   └── assets/
│       ├── logo.svg
│       └── favicon.svg
└── tests/
    ├── __init__.py
    ├── test_auth.py
    ├── test_connection.py
    ├── test_api.py
    ├── test_api_live.py
    ├── test_frontend.py
    ├── test_conversations.py
    ├── test_tickets.py
    ├── test_tools.py
    └── test_challenges_live.py
```

---

## Retos integrados (Fase 04)

- **Reto 01 — Contexto conversacional:** implementado en [services/conversation_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/conversation_service.py) y [services/foundry_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/foundry_service.py) mediante `previous_response_id` de la Responses API, con aislamiento por agente y sesión (`gootwork_sid` + `X-Session-ID`), bloqueo de concurrencia (`409`) y limpieza mediante `DELETE /api/conversations`. Documentación en [docs/reto_01_contexto.md](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/docs/reto_01_contexto.md).
- **Reto 02 — Fuente de datos dinámica:** base SQLite [data/gootwork_support.db](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/data/gootwork_support.db) con 20 tickets (`TK-001` a `TK-020`), consultas de solo lectura en [services/ticket_service.py](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/services/ticket_service.py) y herramientas registradas en `GootWorkSupport:3` (`get_ticket`, `list_tickets`, `get_ticket_statistics`). Documentación en [docs/reto_02_fuente_dinamica.md](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/docs/reto_02_fuente_dinamica.md).
- **Fase 04.3 — Renderizado Markdown y diseño conversacional:** módulo DOM seguro [static/markdown.js](file:///c:/Users/Alu_torre1/Documents/laboratorio_foundry/static/markdown.js) (sin `innerHTML` ni CDNs externos, con soporte para H1–H6, listas anidadas, listas de tareas, tablas, citas, código, normalización conservadora de encabezados y tarjetas de incidencias de solo lectura a partir de metadatos `tickets` devueltos por Flask).

---

## Inicio de la aplicación

1. Inicialice (de forma idempotente) la base de datos SQLite si aún no existe:

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
```

2. Inicie el servidor Flask local:

```powershell
.\.venv\Scripts\python.exe app.py
```

3. Complete el inicio de sesión único mostrado en consola (`https://login.microsoft.com/device`) y abra `http://127.0.0.1:5000`.

## Actualización administrativa de tickets (demostración)

```powershell
.\.venv\Scripts\python.exe -m scripts.update_ticket --ticket-id TK-001 --status Resuelto --resolution "Acceso restablecido mediante regularización de permisos."
```

---

## Pruebas

### Pruebas unitarias (simuladas con mocks y BD temporal, sin consumo de Azure)

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_api tests.test_frontend tests.test_conversations tests.test_tickets tests.test_tools -v
```

### Pruebas reales integradas contra `http://127.0.0.1:5000`

```powershell
.\.venv\Scripts\python.exe -m tests.test_challenges_live
```

---

## Limitaciones actuales

- Prototipo académico local limitado a `127.0.0.1:5000`.
- El historial visual y los contextos locales de conversación viven en memoria y desaparecen al recargar la pestaña o reiniciar el servidor; las consultas de tickets en SQLite sí son persistentes.
- Sin caché persistente de tokens (orientado a computadora institucional compartida).
