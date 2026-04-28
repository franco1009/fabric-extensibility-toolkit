# DynaSync Custom CDC — Hybrid Auth + Bronze Tables

This version gives the user a dropdown to choose authentication mode:

```text
OAuth / Sign in with Microsoft
Service Principal / Client ID + Client Secret
```

The data flow is the same in both modes:

```text
D365 / Dataverse
→ DynaSync custom CDC
→ Fabric Bronze Lakehouse
→ optional Silver / Gold later
```

This version does **not** use Synapse Link, customer ADLS, or storage ACL setup.

## Authentication modes

### OAuth

The user clicks **Sign in with Microsoft**. The frontend uses MSAL and gets delegated tokens for Dataverse, Fabric, and OneLake. No client secret is entered in the browser.

Required Azure App Registration setup:

1. Microsoft Entra ID → App registrations → your app
2. Authentication → Add platform → Single-page application
3. Redirect URI: `http://localhost:5173`
4. API permissions → add delegated permissions:
   - Dynamics CRM: `user_impersonation`
   - Fabric / Power BI: `Workspace.ReadWrite.All`, `Item.ReadWrite.All`, `Lakehouse.ReadWrite.All`
   - Azure Storage: `user_impersonation`
5. Grant admin consent if required.

### Service Principal

The user selects **Service Principal** and enters:

```text
Tenant ID
Client ID
Client Secret VALUE
```

The frontend sends those values to the backend for the current run. The backend uses them to acquire tokens. For production SaaS, store client secrets only server-side after a secure admin onboarding flow.

The service principal must be:

```text
1. Added as a Dataverse Application User with a role that can read metadata/data.
2. Added to the target Fabric workspace with enough permissions to create Lakehouses/items.
3. Allowed by Fabric tenant settings for service principal API access, if your tenant requires that.
```

## Backend

```bat
cd backend
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set in `backend\.env`:

```env
DYNASYNC_EXECUTION_MODE=real
DYNASYNC_ONELAKE_MODE=onelake
```

Use local dry-run mode first if you want to validate Dataverse extraction without writing to OneLake:

```env
DYNASYNC_ONELAKE_MODE=local
```

## Frontend

```bat
cd frontend
npm install
copy .env.example .env
npm run dev
```

Set `frontend\.env` for OAuth defaults:

```env
VITE_API_BASE=http://127.0.0.1:8000
VITE_AZURE_TENANT_ID=your-tenant-id
VITE_AZURE_CLIENT_ID=your-public-spa-client-id
VITE_REDIRECT_URI=http://localhost:5173
```

## First milestone

For the first test:

```text
1. Use one table only, for example account.
2. Keep Silver and Gold unchecked.
3. Create Bronze Lakehouse/table first.
```

If using OAuth, the signed-in user needs Dataverse table access and Fabric workspace access.
If using Service Principal, the service principal needs Dataverse Application User access and Fabric workspace access.
