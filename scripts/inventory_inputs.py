#!/usr/bin/env python3
"""Inventory configured research inputs and record hashes without changing them."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
from datetime import datetime, timezone
from pathlib import Path


SUPPORTED = {
    ".xlsx", ".xlsm", ".csv", ".tsv", ".json", ".jsonl",
    ".md", ".txt", ".docx", ".pdf", ".png", ".jpg", ".jpeg", ".webp",
}
INTERNAL_DIRS = {".consumer-research", "processed", "outputs", ".git", "__pycache__"}


def iso_time(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).replace(microsecond=0).isoformat()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_files(root: Path):
    if root.is_file():
        yield root
        return
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in INTERNAL_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def load_config(project_dir: Path) -> dict:
    config_path = project_dir / "project-config.json"
    with config_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("project-config.json must contain an object")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).expanduser().resolve()
    config = load_config(project_dir)
    source_paths = config.get("source_paths", {})
    if not isinstance(source_paths, dict):
        parser.error("source_paths must be an object")

    records: list[dict] = []
    missing: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for module, configured_paths in sorted(source_paths.items()):
        paths = [configured_paths] if isinstance(configured_paths, str) else configured_paths
        if not isinstance(paths, list) or not all(isinstance(path, str) and path.strip() for path in paths):
            parser.error(f"source_paths.{module} must be a path or a list of paths")
        for raw_path in paths:
            root = Path(raw_path).expanduser().resolve()
            if not root.exists():
                missing.append({"module_id": module, "path": str(root), "status": "missing_source"})
                continue
            for path in iter_files(root):
                key = (module, str(path))
                if key in seen:
                    continue
                seen.add(key)
                stat = path.stat()
                extension = path.suffix.lower()
                records.append({
                    "module_id": module,
                    "path": str(path),
                    "relative_to_source": path.name if root.is_file() else str(path.relative_to(root)),
                    "extension": extension,
                    "supported": extension in SUPPORTED,
                    "mime_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
                    "size_bytes": stat.st_size,
                    "modified_at": iso_time(stat.st_mtime),
                    "sha256": sha256(path),
                })

    payload = {
        "schema_version": "1.0",
        "project": str(project_dir),
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "file_count": len(records),
        "total_bytes": sum(item["size_bytes"] for item in records),
        "files": records,
        "missing_sources": missing,
    }
    output = Path(args.output).expanduser().resolve() if args.output else project_dir / "processed" / "input-manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    print(f"Inventoried {len(records)} files ({len(missing)} missing sources)")
    print(output)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
