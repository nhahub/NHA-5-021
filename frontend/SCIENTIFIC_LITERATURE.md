# Scientific Literature

Open `/research/literature` within the Research Center. Both modes share a temporary search draft. The NVIP Reference Library describes the curated snapshot audited on 25 October 2026. Scientific Paper Search is prepared for a future external publication integration. Both services are unavailable and the frontend sends no search or retrieval requests.

## Local preview

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://localhost:5173/login`. Choose either development preview role, then open Research Center and select Scientific Literature. This page requires no backend in preview. The production build retains its verified-session guard.

## Proposed integration requirements

These are frontend requirements for future agreement. Endpoints, response formats, retrieval methods, and external providers remain open.

- Agree on verified operations for curated reference search and external paper search. Include available modes, query limits, supported filters and sorts, and pagination. The frontend can pass opaque pagination tokens back through the adapter. Provider capabilities determine which controls appear.
- Agree on source detail and supporting passage operations, which may require distinct source and passage identifiers. Return provenance and optional bibliographic metadata with an explicit source type, verified open-access status when available, and an approved public original URL. Supply an excerpt or approved summary only where source-specific rights allow display. Review redistribution and attribution per source.
- Validate and normalize service responses in the feature boundary. Use stable, unique result IDs. Keep bibliographic metadata separate from passages and their locators. Evaluation should measure retrieval and evidence quality independently of dataset integrity. Search relevance is distinct from scientific reliability.
- Confirm backend authentication and enforce access restrictions there. Supply a user-facing indication of real access limits. Reuse the existing `apiFetch` utility where it fits the verified contract, with an abort signal, safe errors, and retry behavior. Keep provider credentials on the server.
- A future verified result may provide an explicitly shareable opaque context ID for Ask NVIP. The URL handoff carries only the validated source kind and ID. It performs no lookup and implies no relationship to a candidate or analysis. Keep private document IDs, draft text, files, and passages out of the handoff.

The result view prepares initial, loading, error, empty, unavailable, access-limited, and paginated success states. Citation copying requires bibliographic metadata for a title, contributor, publication year, and DOI or validated original URL. Bibliographic text is formatted from those fields. Supporting passages appear separately and only when approved data is available.
