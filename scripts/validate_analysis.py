#!/usr/bin/env python3
"""Validate the deterministic parts of a consumer-research analysis contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ecommerce_review import summarize
from source_framework import validated_sections

MODULES = {
    "customer_service", "ecommerce", "video_voc",
    "forum_voc", "google_search", "synthesis",
}
SOURCE_MODULES = MODULES - {"synthesis"}
MODULE_STATUSES = {"complete", "partial", "missing_source", "parse_failed"}
SIGNALS = {"strong", "medium", "weak", "not_observed", "conflicted"}
DETAIL_STATUSES = {"atomic", "needs_detail", "technical_review"}
EVIDENCE_STATUSES = {"sufficient", "partial", "gap", "unknown"}
BROAD_TERMS = {"结构", "质量", "适配", "安装", "性能", "耐用", "包装", "服务"}


class Checker:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def require(self, condition: bool, message: str) -> None:
        if not condition:
            self.errors.append(message)

    def warn(self, condition: bool, message: str) -> None:
        if not condition:
            self.warnings.append(message)


def is_present(value) -> bool:
    return value is not None and value != "" and value != [] and value != {}


def require_fields(checker: Checker, obj: dict, fields: list[str], prefix: str) -> None:
    for field in fields:
        checker.require(is_present(obj.get(field)), f"{prefix}.{field} is required")


def require_keys(checker: Checker, obj: dict, fields: list[str], prefix: str) -> None:
    for field in fields:
        checker.require(field in obj and obj.get(field) is not None, f"{prefix}.{field} is required")


def collect_refs(obj: dict) -> list[str]:
    refs = obj.get("evidence_refs", [])
    return refs if isinstance(refs, list) else []


def validate_need(checker: Checker, need: dict, prefix: str, evidence_ids: set[str]) -> None:
    require_fields(checker, need, [
        "need_id", "parent_theme", "object_or_part", "attribute_or_state",
        "confirmation_question", "journey_stage", "user_consequence", "scope",
        "evidence_refs", "detail_status",
    ], prefix)
    checker.require(need.get("detail_status") in DETAIL_STATUSES, f"{prefix}.detail_status is invalid")
    object_name = str(need.get("object_or_part", "")).strip()
    checker.require(object_name not in BROAD_TERMS, f"{prefix}.object_or_part is too broad: {object_name}")
    question = str(need.get("confirmation_question", ""))
    checker.warn("?" in question or "？" in question, f"{prefix}.confirmation_question should be a question")
    for ref in collect_refs(need):
        checker.require(ref in evidence_ids, f"{prefix} references unknown evidence_id: {ref}")


def validate(data: dict) -> Checker:
    checker = Checker()
    checker.require(data.get("schema_version") == "1.0", "schema_version must be 1.0")
    project = data.get("project")
    checker.require(isinstance(project, dict), "project must be an object")
    if not isinstance(project, dict):
        return checker
    require_fields(checker, project, ["category", "decision_question", "requested_modules"], "project")
    requested = project.get("requested_modules", [])
    checker.require(isinstance(requested, list), "project.requested_modules must be a list")
    if not isinstance(requested, list):
        requested = []
    for module in requested:
        checker.require(module in MODULES, f"Unsupported requested module: {module}")
    report_order = project.get("report_order", [])
    checker.require(isinstance(report_order, list), "project.report_order must be a list")
    if isinstance(report_order, list):
        checker.require(all(item in SOURCE_MODULES and item in requested for item in report_order),
                        "project.report_order must contain requested source modules")

    evidence = data.get("evidence_index", [])
    checker.require(isinstance(evidence, list), "evidence_index must be a list")
    evidence_ids: set[str] = set()
    if isinstance(evidence, list):
        for index, item in enumerate(evidence):
            prefix = f"evidence_index[{index}]"
            checker.require(isinstance(item, dict), f"{prefix} must be an object")
            if not isinstance(item, dict):
                continue
            require_fields(checker, item, [
                "evidence_id", "module_id", "source_file", "locator", "record_id",
                "evidence_level", "allowed_use",
            ], prefix)
            evidence_id = item.get("evidence_id")
            checker.require(evidence_id not in evidence_ids, f"Duplicate evidence_id: {evidence_id}")
            if evidence_id:
                evidence_ids.add(evidence_id)
            checker.require(item.get("module_id") in SOURCE_MODULES, f"{prefix}.module_id is invalid")
            if item.get("original_text") and item.get("market_language") and " / " in str(item.get("market_language")):
                language = str(item.get("market_language")).split(" / ")[-1]
                if not language.lower().startswith("zh"):
                    checker.warn(bool(item.get("translation")), f"{prefix} foreign quote should include translation")

    modules = data.get("modules", [])
    checker.require(isinstance(modules, list), "modules must be a list")
    module_ids: set[str] = set()
    need_ids: set[str] = set()
    if isinstance(modules, list):
        for index, module in enumerate(modules):
            prefix = f"modules[{index}]"
            checker.require(isinstance(module, dict), f"{prefix} must be an object")
            if not isinstance(module, dict):
                continue
            require_fields(checker, module, ["module_id", "status", "limitations"], prefix)
            module_id = module.get("module_id")
            checker.require(module_id in SOURCE_MODULES, f"{prefix}.module_id is invalid")
            checker.require(module_id not in module_ids, f"Duplicate module_id: {module_id}")
            if module_id:
                module_ids.add(module_id)
            status = module.get("status")
            checker.require(status in MODULE_STATUSES, f"{prefix}.status is invalid")
            if status not in {"complete", "partial"}:
                continue
            profile = module.get("material_profile")
            checker.require(isinstance(profile, dict), f"{prefix}.material_profile must be an object")
            if isinstance(profile, dict):
                require_fields(checker, profile, [
                    "material_type", "observation_unit", "raw_count", "effective_count",
                    "market_language", "allowed_use", "prohibited_use",
                ], f"{prefix}.material_profile")
            if "source_framework" in module:
                try:
                    sections = validated_sections(module_id, module["source_framework"])
                except ValueError as error:
                    checker.require(False, f"{prefix}.source_framework: {error}")
                else:
                    for section_id, _, _, _, block in sections:
                        for ref in collect_refs(block):
                            checker.require(ref in evidence_ids, f"{prefix}.{section_id} references unknown evidence_id: {ref}")
            if module_id == "ecommerce" and "review_framework" in module:
                review = module["review_framework"]
                review_prefix = f"{prefix}.review_framework"
                try:
                    summarize(review)
                except (AttributeError, KeyError, TypeError, ValueError) as error:
                    checker.require(False, f"{review_prefix}: {error}")
                else:
                    conclusions = review.get("conclusions")
                    checker.require(isinstance(conclusions, dict), f"{review_prefix}.conclusions must be an object")
                    if isinstance(conclusions, dict):
                        require_fields(checker, conclusions, ["positive", "negative", "objects", "gtm"],
                                       f"{review_prefix}.conclusions")
                    for group in ("positive", "negative", "objects", "actions"):
                        entries = review.get(group, [])
                        checker.require(isinstance(entries, list), f"{review_prefix}.{group} must be a list")
                        if not isinstance(entries, list):
                            continue
                        for item in entries:
                            if not isinstance(item, dict):
                                checker.require(False, f"{review_prefix}.{group} entries must be objects")
                                continue
                            if group == "actions":
                                require_fields(checker, item, ["priority", "issue", "work", "validation"],
                                               f"{review_prefix}.actions")
                            for ref in collect_refs(item):
                                checker.require(ref in evidence_ids, f"{review_prefix}.{group} references unknown evidence_id: {ref}")
            findings = module.get("findings", [])
            needs = module.get("needs", [])
            checker.require(isinstance(findings, list), f"{prefix}.findings must be a list")
            checker.require(isinstance(needs, list), f"{prefix}.needs must be a list")
            if status == "complete":
                checker.warn(len(findings) >= 3, f"{prefix} has fewer than 3 findings")
            for finding_index, finding in enumerate(findings):
                finding_prefix = f"{prefix}.findings[{finding_index}]"
                require_fields(checker, finding, [
                    "finding_id", "title", "claim", "evidence_refs", "decision_effect", "boundary",
                ], finding_prefix)
                for ref in collect_refs(finding):
                    checker.require(ref in evidence_ids, f"{finding_prefix} references unknown evidence_id: {ref}")
            for need_index, need in enumerate(needs):
                need_prefix = f"{prefix}.needs[{need_index}]"
                validate_need(checker, need, need_prefix, evidence_ids)
                need_id = need.get("need_id")
                checker.require(need_id not in need_ids, f"Duplicate source need_id: {need_id}")
                if need_id:
                    need_ids.add(need_id)
            summary = module.get("direct_summary")
            checker.require(isinstance(summary, dict), f"{prefix}.direct_summary must be an object")
            if isinstance(summary, dict):
                require_fields(checker, summary, [
                    "high_frequency", "parts_and_information", "journey", "listing_entry", "caution",
                ], f"{prefix}.direct_summary")

    for module in requested:
        if module in SOURCE_MODULES:
            checker.require(module in module_ids, f"Requested source module missing from modules[]: {module}")

    if "synthesis" in requested:
        synthesis = data.get("synthesis")
        checker.require(isinstance(synthesis, dict), "synthesis must be an object when requested")
        if isinstance(synthesis, dict):
            require_keys(checker, synthesis, [
                "executive_findings", "cross_source_needs", "journey",
                "purchase_info_ranking", "installation_use_ranking", "listing_map",
                "surprises_and_conflicts", "evidence_gaps", "human_review", "limitations",
            ], "synthesis")
            for index, need in enumerate(synthesis.get("cross_source_needs", [])):
                prefix = f"synthesis.cross_source_needs[{index}]"
                validate_need(checker, need, prefix, evidence_ids)
                signals = need.get("source_signals", {})
                checker.require(isinstance(signals, dict), f"{prefix}.source_signals must be an object")
                if isinstance(signals, dict):
                    for module_id, signal in signals.items():
                        checker.require(module_id in SOURCE_MODULES, f"{prefix} has invalid signal module: {module_id}")
                        checker.require(signal in SIGNALS, f"{prefix} has invalid signal: {signal}")
                checker.require(need.get("overall_signal") in SIGNALS, f"{prefix}.overall_signal is invalid")
                checker.require(is_present(need.get("ranking_reason")), f"{prefix}.ranking_reason is required")
            for collection in ("purchase_info_ranking", "installation_use_ranking"):
                for index, row in enumerate(synthesis.get(collection, [])):
                    prefix = f"synthesis.{collection}[{index}]"
                    require_fields(checker, row, [
                        "rank", "need_id", "priority", "user_need", "user_question",
                        "consequence", "evidence_refs", "scope", "reason", "limitation",
                    ], prefix)
                    for ref in collect_refs(row):
                        checker.require(ref in evidence_ids, f"{prefix} references unknown evidence_id: {ref}")
            for index, row in enumerate(synthesis.get("listing_map", [])):
                prefix = f"synthesis.listing_map[{index}]"
                require_fields(checker, row, [
                    "need_id", "user_problem", "must_explain", "proof_required", "evidence_status",
                    "recommended_content", "touchpoints", "safe_boundary",
                ], prefix)
                checker.require(row.get("evidence_status") in EVIDENCE_STATUSES, f"{prefix}.evidence_status is invalid")

    return checker


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis")
    args = parser.parse_args()
    path = Path(args.analysis).expanduser().resolve()
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        print("ERROR: top-level JSON must be an object")
        return 1
    checker = validate(data)
    for warning in checker.warnings:
        print(f"WARNING: {warning}")
    for error in checker.errors:
        print(f"ERROR: {error}")
    if checker.errors:
        print(f"Validation failed: {len(checker.errors)} error(s), {len(checker.warnings)} warning(s)")
        return 1
    print(f"Validation passed: {len(checker.warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
