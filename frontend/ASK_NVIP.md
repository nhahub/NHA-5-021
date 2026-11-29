# Ask NVIP

Ask NVIP lives at `/research/assistant`. Its composer can hold and edit a question during the current page visit. The audited checkout has a prepared knowledge corpus. Question answering and retrieval are unavailable, so the UI disables submission and starts with an empty evidence panel. The frontend makes no research API calls and bundles no corpus contents.

## Local preview

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://localhost:5173/login`, choose the Explorer or Researcher preview, then open Research Center and select Ask NVIP. The development preview needs no backend for this screen. Production retains the workspace sign-in guard.

The page accepts one `question` parameter up to 2,000 characters as an editable draft. It also accepts one catalog `id` and one supported `mission` when both pass the existing catalog format checks. A valid pair provides a link for navigation. The future Scientific Literature handoff can supply one validated `sourceKind` and one explicitly shareable `sourceId` as a source reference. Validation establishes format only. The assistant performs no object lookup or relationship inference. Draft edits live in React state. An explicitly shared URL can prefill a question again, so avoid putting private questions in URLs.

## Proposed integration requirements

These are frontend data needs for a future verified service contract. Final endpoint names, authentication, request and response formats, citation format, and retrieval architecture remain to be agreed.

- Route requests through the feature boundary and reuse the existing `apiFetch` utility where it fits the verified contract. Agree on backend authentication, authorization, input limits, safe error messages, cancellation via an abort signal, and retry behavior. Keep credentials on the server.
- Normalize and validate external data before passing it to the presentation components. The conversation needs user text, plain or structured assistant text blocks, explicit evidence references tied to the claims they support, uncertainty, limitations, abstentions, and optional follow-up questions.
- Return evidence separately with stable unique IDs, supporting passages, provenance, and source metadata where known. The view can display source type, author or institution, dates, DOI or other locator, and original source URL. The client resolves references to returned evidence by ID and flags unresolved references. The service and evaluations must establish whether the passage actually supports the claim. Retrieval similarity should stay distinct from scientific confidence and answer quality.
- Evaluate abstentions, citation support, and generated answer quality independently of corpus integrity checks. Candidate classifications remain provisional scientific evidence. Review redistribution rights for each source before exposing passages.
- Agree on allowed context fields and obtain explicit user direction before future transmission of scientific files or private measurements. Keep the same evidence model for both roles. Backend authorization must control data access when a service exists.
