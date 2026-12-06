"""Phase A: preserve the original input byte-for-byte and inventory it."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nvip_common import (BRONZE, read_existing_documents_meta, sha256_file,
                         source_root, utc_now, write_csv, write_json)

ROLE_BY_FOLDER = {
    "raw": "original_external_source",
    "processed": "preexisting_derived_dataset",
    "project": "preexisting_project_documentation_snapshot",
    "student": "preexisting_educational_content",
    "simulator": "preexisting_simulator_content",
    "evaluation": "preexisting_evaluation_data",
    "verification": "preexisting_verification_evidence",
    "licenses": "preexisting_rights_reference",
}

TOP_FILES = {
    "README.md": "preexisting_project_documentation",
    "DATA_DICTIONARY.md": "preexisting_project_documentation",
    "LICENSES.md": "preexisting_rights_documentation",
    "source_manifest.json": "preexisting_provenance_manifest",
    "source_selection.json": "preexisting_source_selection",
    "coverage.json": "preexisting_coverage_metrics",
    ".gitignore": "preexisting_repository_config",
}


def classify(relpath: str) -> str:
    top = relpath.split("/")[0]
    if top in ROLE_BY_FOLDER:
        return ROLE_BY_FOLDER[top]
    return TOP_FILES.get(relpath, "preexisting_other")


def main() -> int:
    src = source_root()
    dest_root = BRONZE / "original_sources" / "AI_Data"
    if dest_root.exists():
        shutil.rmtree(dest_root)
    shutil.copytree(src, dest_root, copy_function=shutil.copy2)

    manifest = json.loads((src / "source_manifest.json").read_text(encoding="utf-8"))
    doc_meta = read_existing_documents_meta()
    records = {r["document_id"]: r for r in manifest["records"]}

    inventory = []
    checksums = []
    total_bytes = 0
    for path in sorted(src.rglob("*")):
        if not path.is_file():
            continue
        relpath = path.relative_to(src).as_posix()
        size = path.stat().st_size
        digest = sha256_file(path)
        copy_digest = sha256_file(dest_root / relpath)
        if digest != copy_digest:
            raise RuntimeError(f"bronze copy hash mismatch: {relpath}")
        total_bytes += size
        inventory.append({
            "relative_path": relpath,
            "folder": relpath.split("/")[0] if "/" in relpath else "(root)",
            "extension": path.suffix.lower() or "(none)",
            "size_bytes": size,
            "sha256": digest,
            "classified_role": classify(relpath),
        })
        checksums.append({"relative_path": relpath, "sha256": digest, "size_bytes": size})

    # One registry record per declared source, plus any raw file not in the manifest.
    registry = []
    raw_files = {p.name: p for p in (src / "raw").iterdir() if p.is_file()}
    seen_raw = set()
    for doc_id, rec in records.items():
        raw_name = Path(rec.get("raw_path", "")).name
        meta = doc_meta.get(doc_id, {})
        if raw_name:
            seen_raw.add(raw_name)
        registry.append({
            "document_id": doc_id,
            "status": rec.get("status"),
            "http_status": rec.get("http_status"),
            "title": meta.get("title", ""),
            "requested_url": rec.get("requested_url", ""),
            "final_url": rec.get("final_url", ""),
            "institution": meta.get("institution", "NASA" if doc_id.startswith("NASA") else "W3C"),
            "retrieved_at_utc": rec.get("retrieved_at_utc", ""),
            "raw_path": rec.get("raw_path", ""),
            "raw_sha256": rec.get("raw_sha256", ""),
            "bytes": rec.get("bytes", 0),
            "word_count": rec.get("word_count", 0),
            "passage_count": rec.get("passage_count", 0),
            "corpus_role": rec.get("corpus_role", ""),
            "preexisting_processed_path": rec.get("processed_path", ""),
            "rights": meta.get("rights", ""),
            "license_url": meta.get("license_url", ""),
            "copyright_notice": meta.get("copyright_notice", ""),
            "publication_date": meta.get("publication_date", ""),
            "exclusion_reason": rec.get("exclusion_reason", rec.get("error", "")),
        })
    for name, path in sorted(raw_files.items()):
        if name in seen_raw:
            continue
        registry.append({
            "document_id": path.stem,
            "status": "present_unregistered",
            "raw_path": f"raw/{name}",
            "raw_sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        })

    write_csv(BRONZE / "file_inventory.csv", inventory)
    write_csv(BRONZE / "checksums.csv", checksums)
    write_csv(BRONZE / "source_registry.csv", registry)

    bronze_manifest = {
        "layer": "bronze",
        "built_at_utc": utc_now(),
        "source_root": str(src),
        "preserved_copy": str(dest_root),
        "preservation_mode": "byte_for_byte_copy_with_metadata",
        "file_count": len(inventory),
        "total_bytes": total_bytes,
        "source_records_declared": len(records),
        "source_records_prepared": sum(1 for r in records.values() if r["status"] == "prepared"),
        "source_records_excluded": sum(1 for r in records.values() if r["status"] == "excluded"),
        "raw_files_present": len(raw_files),
        "role_counts": _count(inventory, "classified_role"),
        "extension_counts": _count(inventory, "extension"),
        "verification": {
            "copy_hashes_match_source": True,
            "files_verified": len(inventory),
        },
    }
    write_json(BRONZE / "bronze_manifest.json", bronze_manifest)
    print(f"bronze: {len(inventory)} files, {total_bytes} bytes, all hashes verified")
    return 0


def _count(rows: list[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for row in rows:
        out[row[key]] = out.get(row[key], 0) + 1
    return dict(sorted(out.items()))


if __name__ == "__main__":
    raise SystemExit(main())
