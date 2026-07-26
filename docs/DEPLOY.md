# Deploying LegalAssist to Azure

A minimal path using **Azure Container Apps** (ACA). Adjust names/regions to taste.

## Prerequisites
- Azure CLI (`az login`)
- The Postgres Flexible Server and Azure OpenAI resource from the README
- pgvector allowlisted (`azure.extensions` → `VECTOR`) and `schema.sql` applied

## 1. Build & push the image

```bash
RG=legalassist-rg
LOC=eastus
ACR=legalassistacr$RANDOM

az group create -n $RG -l $LOC
az acr create -n $ACR -g $RG --sku Basic --admin-enabled true
az acr build -r $ACR -t legalassist:latest .
```

## 2. Create the Container App

```bash
az containerapp env create -n legalassist-env -g $RG -l $LOC

az containerapp create \
  -n legalassist -g $RG \
  --environment legalassist-env \
  --image $ACR.azurecr.io/legalassist:latest \
  --registry-server $ACR.azurecr.io \
  --target-port 8000 --ingress external \
  --min-replicas 1 --max-replicas 3 \
  --env-vars \
     PGHOST=your-server.postgres.database.azure.com \
     PGDATABASE=legalassist \
     PGUSER=your_admin_user \
     AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com \
     AZURE_OPENAI_API_VERSION=2024-10-21 \
     EMBED_DEPLOYMENT=text-embedding-3-small \
     CHAT_DEPLOYMENT=gpt-4o-mini \
     EMBED_DIM=1536
```

## 3. Secrets

Store credentials as Container App secrets rather than plain env vars:

```bash
az containerapp secret set -n legalassist -g $RG \
  --secrets pgpassword=... aoaikey=...

az containerapp update -n legalassist -g $RG \
  --set-env-vars PGPASSWORD=secretref:pgpassword AZURE_OPENAI_API_KEY=secretref:aoaikey
```

## Production hardening

- **Use Managed Identity** instead of keys:
  - Azure OpenAI: grant the app's identity the *Cognitive Services OpenAI User* role
    and use `DefaultAzureCredential` + `get_bearer_token_provider` instead of `api_key`.
  - Postgres: enable **Microsoft Entra authentication** and connect with a token.
- Restrict Postgres networking to a **private endpoint** / VNet; disable public access.
- Put the app behind **Azure Front Door / API Management** for auth, rate limiting, WAF.
- Turn on **diagnostic logs** and set alerts on 5xx rate and DB connection saturation.
- Run `scripts/init_db.py` once as a one-off job, not on every container start.
