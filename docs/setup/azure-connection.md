# Connect GitHub Actions to Azure

The [Azure connection workflow](../../.github/workflows/azure-connection.yml) verifies that GitHub Actions can sign in to Azure and read the project's development resource group. It runs manually from `main`. It uses short-lived OpenID Connect (OIDC) tokens and does not store a client secret. It has no steps that provision or deploy services.

## Azure setup

1. Use the project development resource group in the approved Azure subscription. Create a dedicated user-assigned managed identity called `id-nvip-github-dev` in that group.
2. On the managed identity, add a federated credential under **Federated credentials**. Choose **Other issuer** to enter the subject exactly. This repository uses GitHub's immutable subject format.
3. In the resource group's **Access control (IAM)**, assign the Azure **Reader** role to the managed identity at that group's scope. Use the subscription ID, tenant ID, and identity **Client ID** in GitHub.

| Federated credential field | Value |
|---|---|
| Name | `github-main` |
| Issuer | `https://token.actions.githubusercontent.com` |
| Subject | `repo:HassanG04@159731999/AI_in_Space@1387809367:ref:refs/heads/main` |
| Audience | `api://AzureADTokenExchange` |

[Create the federated credential in Azure](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-create-trust-user-assigned-managed-identity) · [GitHub OIDC subject formats](https://docs.github.com/en/actions/reference/security/oidc) · [Azure role assignments](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-portal)

## GitHub setup and verification

In the repository, open **Settings → Secrets and variables → Actions → Variables**. Add `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` and `AZURE_RESOURCE_GROUP`. These values identify the Azure resources. Enter the managed identity's client ID in `AZURE_CLIENT_ID`. Once the workflow is on `main`, open **Actions → Azure connection → Run workflow** and select `main`. Success means Azure accepted the GitHub identity and the identity could read the resource group.

If Azure rejects the token, verify the issuer, audience and exact subject. If sign-in succeeds and reading the group fails, verify the subscription, group name, and Reader assignment. New role assignments can take time to propagate. [Microsoft's Azure Login guidance](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect)

The [project architecture](../pipeline.md) covers the later Azure Data Lake and Data Factory work. Give each deployment or data workflow its own identity and permissions when that service is selected.
