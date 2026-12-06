# Production integration, 6 December 2026

| Branch | Disposition |
|---|---|
| main | Integration base 418669c. Rollback tag `pre-deploy-2026-12-06`. |
| hassan-gebril | Remote tip was already in main. Integrated the local tested science backend, evaluation evidence and light-curve pipeline. |
| fares-ahmed | Already in main. |
| shahd-usama | Integrated history, retained interactive planet inspection, attributed surface textures and theme-aware charts. Zeina’s landing and navigation take precedence. |
| zeina-emad | Integrated 5caf663 with account routes, role navigation, charts, data file support and cinematic frontend. Packaging and inference checks follow the single-model contract. |
| fares-hesham | Skipped. NVIP_Presentation.pptx is 18,691,454 bytes and exceeds the release limit. |

The backend suite ran 261 tests, including account and access checks. Fourteen were skipped and none failed. The frontend passed all 111 unit tests, ESLint and the production build. Desktop and mobile browser checks used a test identity and real gallery inference. Water remains inconclusive. The database administrator owns the account migration in this release. See the [handoff](../../../docs/setup/account-management.md).
