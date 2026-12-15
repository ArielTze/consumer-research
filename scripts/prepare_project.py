#!/usr/bin/env python3
"""Create or update a consumer-research project without touching source data."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


MODULES = {
    "customer_service",
    "ecommerce",
    "video_voc",
    "forum_voc",
    "google_search",
    "synthesis",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_sources(values: list[str]) -> dict[str, str | list[str]]:
    by_module: dict[str, list[str]] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"--source must be MODULE=PATH: {value}")
        module, raw_path = value.split("=", 1)
        module = module.strip()
        if module not in MODULES - {"synthesis"}:
            raise ValueError(f"Unsupported source module: {module}")
        if not raw_path.strip():
            raise ValueError(f"Missing source path for module: {module}")
        path = str(Path(raw_path.strip()).expanduser().resolve())
        by_module.setdefault(module, []).append(path)
    return {
        module: paths[0] if len(paths) == 1 else paths
        for module, paths in by_module.items()
    }


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return data


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--objective", required=True)
    parser.add_argument("--modules", required=True, help="Comma-separated module IDs")
    parser.add_argument("--source", action="append", default=[], help="MODULE=PATH (repeat for multiple files or folders)")
    parser.add_argument("--market", default="unknown")
    parser.add_argument("--languages", default="unknown")
    parser.add_argument("--date-range", default="unknown")
    parser.add_argument("--product-boundary", action="append", default=[])
    parser.add_argument("--brand-scope", default="unknown")
    parser.add_argument("--replace", action="store_true", help="Replace existing config")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).expanduser().resolve()
    requested = [item.strip() for item in args.modules.split(",") if item.strip()]
    unknown = sorted(set(requested) - MODULES)
    if unknown:
        parser.error(f"Unsupported modules: {', '.join(unknown)}")
    if not requested:
        parser.error("At least one module is required")

    try:
        sources = parse_sources(args.source)
    except ValueError as exc:
        parser.error(str(exc))

    project_dir.mkdir(parents=True, exist_ok=True)
    for relative in (".consumer-research/logs", "processed", "outputs"):
        (project_dir / relative).mkdir(parents=True, exist_ok=True)

    config_path = project_dir / "project-config.json"
    existing = {} if args.replace else load_json(config_path)
    now = utc_now()
    created_at = existing.get("created_at", now)
    existing_sources = existing.get("source_paths", {})
    if not isinstance(existing_sources, dict):
        existing_sources = {}
    existing_sources.update(sources)

    config = {
        "schema_version": "1.0",
        "project_id": existing.get("project_id", project_dir.name),
        "category": args.category,
        "decision_question": args.objective,
        "requested_modules": requested,
        "market": args.market,
        "languages": [x.strip() for x in args.languages.split(",") if x.strip()],
        "date_range": args.date_range,
        "product_boundaries": args.product_boundary,
        "brand_scope": args.brand_scope,
        "source_paths": existing_sources,
        "output_dir": str((project_dir / "outputs").resolve()),
        "created_at": created_at,
        "updated_at": now,
    }
    write_json(config_path, config)

    state_path = project_dir / ".consumer-research" / "state.json"
    old_state = {} if args.replace else load_json(state_path)
    old_modules = old_state.get("modules", {})
    if not isinstance(old_modules, dict):
        old_modules = {}
    module_state = {
        module: old_modules.get(module, {"status": "not_started"})
        for module in requested
    }
    state = {
        "schema_version": "1.0",
        "project_config": str(config_path),
        "modules": module_state,
        "artifacts": old_state.get("artifacts", []),
        "open_questions": old_state.get("open_questions", []),
        "updated_at": now,
    }
    write_json(state_path, state)

    print(f"Project ready: {project_dir}")
    print(f"Config: {config_path}")
    print(f"Modules: {', '.join(requested)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
