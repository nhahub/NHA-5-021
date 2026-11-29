"""NVIP Imagery UI Builder.

Generates the local, self-contained F3/F4/F5 Visual Intelligence Explorer review page
from UI source templates, image manifests, and pair registration diagnostics.
"""

import html
import json
from pathlib import Path
from typing import Any, Dict, List

from .annotation import create_sample_annotations

UI_DIR = Path(__file__).resolve().parent / "ui"


def load_ui_assets() -> Dict[str, str]:
    """Load UI source files: HTML template, CSS stylesheet, and JavaScript application."""
    template_path = UI_DIR / "template.html"
    css_path = UI_DIR / "viewer.css"
    js_path = UI_DIR / "viewer.js"

    return {
        "template": template_path.read_text(encoding="utf-8"),
        "css": css_path.read_text(encoding="utf-8"),
        "js": js_path.read_text(encoding="utf-8"),
    }


def build_pair_options(pairs: List[Dict[str, Any]]) -> str:
    """Generate HTML <option> tags for the pair selection dropdown."""
    options = []
    for idx, pair in enumerate(pairs):
        dates = pair.get("dates", ["Unknown", "Unknown"])
        label = " / ".join(dates)
        diag = pair.get("global_diagnostic", {})
        shift = diag.get("shift_yx_pixels", [0, 0])
        supported_patches = pair.get("supported_patch_count", 0)

        # Flag July or rejected pairs
        involves_july = any(d and d.startswith("2024-07") for d in dates)
        status_tag = "Flagged: July artifacts" if involves_july else "Candidate prototype"

        text = f"{label} | Shift: {shift} | {supported_patches}/6 patches ({status_tag})"
        selected = ' selected="selected"' if idx == 0 else ""
        options.append(f'<option value="{idx}"{selected}>{html.escape(text)}</option>')

    return "\n        ".join(options)


def build_review_html(
    report: Dict[str, Any],
    records: List[Dict[str, Any]],
    destination: Path,
) -> Path:
    """Compose the self-contained HTML review artifact with embedded data and UI assets."""
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    assets = load_ui_assets()
    sample_annotations = create_sample_annotations(
        primary_image_id=records[0].get("asset_id", "") if records else "",
        pair_id="_".join(report.get("pairs", [{}])[0].get("dates", ["2024-06-01", "2024-06-15"])),
    )

    data_payload = {
        "manifest": {"records": records},
        "report": report,
        "sample_annotations": sample_annotations,
    }

    # Generate pair options
    pair_options_html = build_pair_options(report.get("pairs", []))

    # Substitute template placeholders
    output_html = assets["template"]
    output_html = output_html.replace(
        "<!-- INLINE_CSS -->",
        f"<style>\n{assets['css']}\n</style>",
    )
    output_html = output_html.replace(
        "<!-- PAIR_OPTIONS -->",
        pair_options_html,
    )
    json_data = json.dumps(data_payload, ensure_ascii=False, indent=None)
    # Safe JSON embedding: escape HTML special characters to prevent </script> injection
    json_data = json_data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    output_html = output_html.replace(
        "<!-- INLINE_DATA -->",
        f"<script>\nwindow.__NVIP_DATA__ = {json_data};\n</script>",
    )
    output_html = output_html.replace(
        "<!-- INLINE_JS -->",
        f"<script>\n{assets['js']}\n</script>",
    )

    destination.write_text(output_html, encoding="utf-8")
    return destination
