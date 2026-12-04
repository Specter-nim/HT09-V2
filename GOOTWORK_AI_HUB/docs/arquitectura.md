# Arquitectura General — GootWork AI Hub (Fase 04)

## Diagrama de arquitectura (Mermaid)

```mermaid
flowchart LR
    U["Navegador Web (HTML5 / CSS3 / JS)"] -->|"GET /, /api/health, /api/agents\nPOST /api/chat (X-Session-ID + Cookie)"| F["Backend Flask (127.0.0.1:5000)"]
    F -->|"Aislamiento y previous_response_id"| CS["ConversationService (Memoria)"]
    F -->|"DeviceCodeCredential (Entra ID)"| AS["AuthService"]
    F -->|"AIProjectClient + Responses API"| FS["FoundryService"]
    FS -->|"agent_reference: GootWorkPeople"| P["Microsoft Foundry: GootWorkPeople (PDF)"]
    FS -->|"agent_reference: GootWorkSupport:3"| S["Microsoft Foundry: GootWorkSupport (MCP + Tools)"]
    FS -->|"function_call / function_call_output"| TS["ToolService (Solo Support)"]
    TS -->|"Lectura parametrizada (?mode=ro)"| TKS["TicketService"]
    TKS --> DB[("SQLite: data/gootwork_support.db")]
    ADM["Operador Local (scripts/update_ticket.py)"] -->|"Transacción UPDATE"| DB
```

## Representación textual alternativa

```text
[Navegador Web (index.html / style.css / script.js)]
   |  (Rutas relativas + X-Session-ID + Cookie HttpOnly gootwork_sid)
   v
[Backend Flask: app.py (127.0.0.1:5000)]
   |-- ConversationService (memoria: conversation_id <-> last_response_id)
   |-- AuthService (DeviceCodeCredential reutilizada en memoria)
   '-- FoundryService (AIProjectClient + get_openai_client() + responses.create)
          |-- GootWorkPeople  --> Microsoft Foundry (gpt-5-mini + File Search PDF)
          '-- GootWorkSupport:3 --> Microsoft Foundry (gpt-5-mini + mcp + Function Calling)
                                   '-- function_call -> ToolService -> TicketService (?mode=ro) -> SQLite (gootwork_support.db)

[Operador Local: scripts/update_ticket.py] --(UPDATE transaccional)--> [SQLite: gootwork_support.db]
```

