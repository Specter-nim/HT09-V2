# Arquitectura de Seguridad — GootWork AI Hub

## 1. Capas de defensa implementadas

1. **Autenticación separada por entorno ([services/auth_service.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/services/auth_service.py)):**
   - **Local:** `DeviceCodeCredential` o `InteractiveBrowserCredential`.
   - **Producción (`AZURE_AUTH_MODE=production`):** exclusivamente `ClientSecretCredential`, sin fallback interactivo.
2. **Aislamiento de sesiones (`gootwork_sid` + `X-Session-ID`):**
   - Acceso directo sin código de demostración para evaluación académica; cada navegador y pestaña obtiene un identificador de sesión aislado para su historial conversacional.
3. **Cookies y cabeceras HTTP ([app.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/app.py)):**
   - Cookies `HttpOnly`, `SameSite=Lax` y `Secure=True` en producción.
   - Cabeceras: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin` y `Content-Security-Policy`.
4. **Límite de solicitudes persistente (`rate_limits`):**
   - Control de tasa por sesión almacenado en SQLite/PostgreSQL (30 solicitudes/minuto por defecto), evitando depender de contadores en memoria en entornos serverless.
5. **Guardrails contextuales de entrada y salida ([services/security_service.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/services/security_service.py)):**
   - Clasificación contextual (distingue recuperación legítima de contraseña propia vs solicitud de credenciales de administrador).
   - Bloqueo de prompt injection (directo, falsa autoridad, SQLi, fragmentado), solicitudes de información interna y preguntas generales fuera de ámbito.
   - Validación de salida contra fugas de secretos/variables de entorno, acciones de escritura inventadas, afirmaciones de búsqueda web y suplantación de identidad.
6. **Herramientas de solo lectura ([services/tool_service.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/services/tool_service.py), [services/ticket_service.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/services/ticket_service.py)):**
   - Lista cerrada (`get_ticket`, `list_tickets`, `get_ticket_statistics`) exclusiva para `GootWorkSupport`.
   - Consultas SQL parametrizadas y conexión de solo lectura (`?mode=ro` en SQLite, `SET TRANSACTION READ ONLY` en PostgreSQL).
7. **Renderizado Frontend seguro ([static/markdown.js](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/static/markdown.js)):**
   - Construcción exclusivamente por nodos DOM (`createElement` / `textContent`), sin `innerHTML`.

## 2. Limitaciones conocidas

- Ningún filtro determinista ni instrucción de modelo garantiza invulnerabilidad absoluta frente a ataques de ingeniería social o parafraseo extremo.
- La demostración académica permite acceso directo a `/api/chat`, protegido mediante límites de solicitudes persistentes por sesión (`rate_limits`) para reducir el abuso de recursos de Azure.
