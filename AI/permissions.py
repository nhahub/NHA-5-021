"""Server-owned permissions for Researcher-only operations."""

SCIENTIFIC_PERMISSIONS = {
    ("POST", "/api/classify/image"): "image-classification",
    ("POST", "/api/priority"): "research-prioritization",
    ("POST", "/api/research/ask"): "research-questions",
    ("POST", "/api/research/conversations"): "research-questions",
    ("GET", "/api/research/paper-sync"): "researcher-literature",
    ("GET", "/api/research/papers"): "researcher-literature",
    ("GET", "/api/science/signals"): "light-curves",
}


def researcher_denial(role, permission):
    role = role.lower() if isinstance(role, str) else None
    if role == "researcher":
        return None
    if role == "explorer":
        return 403, {"error": "This feature requires a Researcher account.", "required_permission": permission}
    return 401, {"error": "A valid account session is required."}
