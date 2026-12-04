# Guía de Despliegue — GootWork AI Hub (GitHub + Vercel + Neon + Entra ID)

## 1. Ejecución local

1. Activa el entorno virtual e inicializa/migra la base SQLite de forma idempotente:

```powershell
.\.venv\Scripts\python.exe -m scripts.migrate_db
```

2. Verifica que [.env](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/.env) tenga `AZURE_AUTH_MODE=local`, `AZURE_AUTH_METHOD=device_code` y `DATABASE_BACKEND=sqlite`.
3. Inicia el servidor local:

```powershell
.\.venv\Scripts\python.exe app.py
```

4. Completa el código temporal en `https://login.microsoft.com/device` y abre `http://127.0.0.1:5000`.

---

## 2. Preparación del repositorio privado en GitHub

1. Verifica que `.gitignore` excluya `.env`, `.env.*` (excepto `.env.example`), `.venv/`, `venv/`, `.vercel/`, `*.db`, `*.sqlite*`, `*.log` y cachés de tokens.
2. Inicializa el repositorio y verifica antes de hacer commit que no haya secretos rastreados:

```powershell
git init
git status
```

3. Crea un repositorio **privado** en GitHub y vincula el remoto **solo después de confirmar que `git status` no incluye `.env` ni `*.db`**:

```powershell
git add .
git commit -m "feat: preparar GootWork AI Hub para GitHub y Vercel"
git branch -M main
git remote add origin https://github.com/<tu-usuario>/<tu-repo>.git
git push -u origin main
```

---

## 3. Registro de aplicación en Microsoft Entra ID y RBAC

Vercel no permite autenticación interactiva (`DeviceCodeCredential`). Para producción se requiere `ClientSecretCredential`:

1. En **Microsoft Entra ID → App registrations → New registration**, registra una aplicación (ej. `gootwork-ai-hub-prod`).
2. Copia el **Application (client) ID** (`AZURE_CLIENT_ID`) y el **Directory (tenant) ID** (`AZURE_TENANT_ID`).
3. En **Certificates & secrets → New client secret**, genera un secreto y guarda su **Value** (`AZURE_CLIENT_SECRET`). *Nunca lo subas a GitHub.*
4. En el recurso de **Azure AI Foundry / Cognitive Services** del proyecto, asigna al Service Principal el rol mínimo necesario (**Cognitive Services User** o rol personalizado con acceso de lectura/invocación de agentes, incluyendo `Microsoft.CognitiveServices/accounts/AIServices/agents/read` si se consultan metadatos).

---

## 4. Base de datos externa (Neon PostgreSQL)

1. Crea un proyecto gratuito en **Neon** (`https://neon.tech`) y copia la cadena de conexión `DATABASE_URL` (`postgresql://...?sslmode=require`).
2. Ejecuta la migración idempotente una sola vez desde tu máquina local apuntando a Neon (sin borrar datos):

```powershell
$env:DATABASE_BACKEND="postgresql"
$env:DATABASE_URL="postgresql://<usuario>:<password>@<host>/<db>?sslmode=require"
.\.venv\Scripts\python.exe -m scripts.migrate_db
```

---

## 5. Variables de entorno en Vercel

Configura en **Vercel → Project Settings → Environment Variables**:

| Variable | Valor en Producción |
| --- | --- |
| `FOUNDRY_PROJECT_ENDPOINT` | URL de tu proyecto en Microsoft Foundry |
| `AZURE_OPENAI_ENDPOINT` | URL OpenAI del recurso Foundry |
| `AZURE_TENANT_ID` | ID del tenant de Entra ID |
| `AZURE_AUTH_MODE` | `production` |
| `AZURE_AUTH_METHOD` | `client_secret` |
| `AZURE_CLIENT_ID` | Client ID del App Registration |
| `AZURE_CLIENT_SECRET` | Client Secret generado |
| `DATABASE_BACKEND` | `postgresql` |
| `DATABASE_URL` | Cadena de conexión de Neon |
| `FLASK_SECRET_KEY` | Clave aleatoria larga (mínimo 32 bytes hex) |
| `DEMO_ACCESS_CODE` | Código de acceso para evaluación del profesor |

---

## 6. Despliegue, verificación y rollback en Vercel

1. Importa el repositorio privado de GitHub desde **Vercel → Add New Project**.
2. Vercel detectará [.python-version](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/.python-version), [requirements.txt](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/requirements.txt), [vercel.json](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/vercel.json) y la instancia WSGI `app` en [app.py](file:///c:/Users/Alu_torre1/Downloads/laboratorio_foundry/laboratorio_foundry/app.py).
3. Haz clic en **Deploy** y revisa los logs en **Vercel → Deployments → Logs**.
4. Abre la URL pública, ingresa el `DEMO_ACCESS_CODE` y prueba `GootWorkPeople` y `GootWorkSupport` (incluyendo recarga de página y consulta de tickets).
5. **Actualizaciones futuras:** `git push origin main` dispara un nuevo despliegue automático.
6. **Rollback:** desde **Vercel → Deployments**, selecciona el despliegue anterior estable y pulsa **Instant Rollback**.
