# Connect GitHub Actions to Azure

The [Azure connection workflow](../../.github/workflows/azure-connection.yml) checks the configured web app from `main` using short-lived OpenID Connect tokens. The [deployment workflow](../../.github/workflows/deploy-exoplanet-demo.yml) builds and publishes the website and models.

## Azure setup

1. The `ai-in-space` Linux web app and its user-assigned GitHub identity `id-ai-in-space-github` are in `FaresFinalProject`.
2. On the managed identity, add a federated credential under **Federated credentials**. Choose **Other issuer** to enter the subject exactly. This repository uses GitHub's immutable subject format.
3. Assign **Website Contributor** to the GitHub identity at the web app scope. The web app uses a separate system-assigned identity for database reads.

| Federated credential field | Value |
|---|---|
| Name | `github-main` |
| Issuer | `https://token.actions.githubusercontent.com` |
| Subject | `repo:HassanG04@159731999/AI_in_Space@1387809367:ref:refs/heads/main` |
| Audience | `api://AzureADTokenExchange` |

[Create the federated credential in Azure](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-create-trust-user-assigned-managed-identity) · [GitHub OIDC subject formats](https://docs.github.com/en/actions/reference/security/oidc) · [Azure role assignments](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal)

## GitHub setup and verification

In the repository, open **Settings → Secrets and variables → Actions → Variables**. Add `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP` and `AZURE_EXOPLANET_APP`. These values identify the Azure resources. Enter the managed identity's client ID in `AZURE_CLIENT_ID`. Once the workflow is on `main`, open **Actions → Azure connection → Run workflow** and select `main`. Success means Azure accepted the GitHub identity and the identity could read the web app.

If Azure rejects the token, verify the issuer, audience and exact subject. If sign-in succeeds and reading the web app fails, verify the subscription, group name, app name and site-level role assignment. New role assignments can take time to propagate. [Microsoft's Azure Login guidance](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect)

The [project architecture](../pipeline.md) covers the later Azure Data Lake and Data Factory work. Give each deployment or data workflow its own identity and permissions when that service is selected.

## Azure SQL catalog

The database target is `NASA_DB` on `depiserver5645.database.windows.net`. Before enabling SQL reads, an operator with database schema and import permissions runs `python -m AI.load_sql_catalog depiserver5645.database.windows.net` using Microsoft ODBC Driver 18 and the project's Python dependencies. The importer verifies the release against the model manifest and checks every stored record before committing.

In `NASA_DB`, create a database user for the web app's system-assigned identity and grant it `SELECT` on `dbo.NVIPCatalogItems`. Configure the web app setting `NVIP_SQL_SERVER` with the logical server hostname after importing the catalog and authorizing the app. A successful `GET /api/catalog?mission=TESS` then includes `source` set to `azure-sql` and matching records. An unavailable configured database returns HTTP 503. Local runs with no SQL server configured use the bundled catalog.
