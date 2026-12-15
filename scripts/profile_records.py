#!/usr/bin/env python3
"""Profile CSV/TSV/JSON/JSONL/XLSX inputs before semantic analysis."""

from __future__ import annotations

import argparse
import csv
import io
import itertools
import json
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET


TABULAR_EXTENSIONS = {".csv", ".tsv", ".json", ".jsonl", ".xlsx", ".xlsm"}
ENCODINGS = ("utf-8-sig", "utf-8", "gb18030", "cp1252")
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def read_text(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    for encoding in ENCODINGS:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def normalize_header(value: object, index: int) -> str:
    text = str(value).strip() if value is not None else ""
    return text or f"column_{index + 1}"


def summarize_rows(rows, max_rows: int) -> dict:
    iterator = iter(rows)
    first = None
    for candidate in iterator:
        candidate_values = candidate.values() if isinstance(candidate, dict) else candidate
        if any(str(value).strip() for value in candidate_values if value is not None):
            first = candidate
            break
    if first is None:
        return {"row_count": 0, "columns": [], "missing": {}, "top_values": {}}

    if isinstance(first, dict):
        headers = [str(key) for key in first.keys()]
        data_iter = itertools.chain([first], iterator)
        get_values = lambda row: [row.get(header) for header in headers]
    else:
        first_values = list(first)
        headers = [normalize_header(value, i) for i, value in enumerate(first_values)]
        data_iter = iterator
        get_values = lambda row: list(row)

    missing = Counter({header: 0 for header in headers})
    frequencies = {header: Counter() for header in headers}
    count = 0
    truncated = False
    for row in data_iter:
        if count >= max_rows:
            truncated = True
            break
        values = get_values(row)
        if not any(str(value).strip() for value in values if value is not None):
            continue
        count += 1
        for index, header in enumerate(headers):
            value = values[index] if index < len(values) else None
            text = "" if value is None else str(value).strip()
            if not text:
                missing[header] += 1
            elif len(frequencies[header]) < 2000 or text in frequencies[header]:
                frequencies[header][text] += 1

    return {
        "row_count": count,
        "truncated_at_max_rows": truncated,
        "columns": headers,
        "missing": dict(missing),
        "top_values": {
            header: [{"value": value, "count": n} for value, n in counter.most_common(10)]
            for header, counter in frequencies.items()
        },
    }


def profile_csv(path: Path, max_rows: int) -> dict:
    text, encoding = read_text(path)
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",\t;|")
        delimiter = dialect.delimiter
    except csv.Error:
        pass
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    result = summarize_rows(reader, max_rows)
    result.update({"encoding": encoding, "delimiter": delimiter})
    return result


def profile_json(path: Path, max_rows: int) -> dict:
    text, encoding = read_text(path)
    if path.suffix.lower() == ".jsonl":
        def records():
            for line in text.splitlines():
                if line.strip():
                    yield json.loads(line)
        rows = records()
    else:
        data = json.loads(text)
        if isinstance(data, list):
            rows = data
        elif isinstance(data, dict):
            for key in ("records", "items", "data", "results"):
                if isinstance(data.get(key), list):
                    rows = data[key]
                    break
            else:
                rows = [data]
        else:
            rows = [{"value": data}]
    result = summarize_rows(rows, max_rows)
    result["encoding"] = encoding
    return result


def column_index(reference: str) -> int:
    match = re.match(r"([A-Z]+)", reference.upper())
    if not match:
        return 0
    value = 0
    for char in match.group(1):
        value = value * 26 + ord(char) - 64
    return value - 1


def shared_strings(archive: zipfile.ZipFile) -> list[str]:
    name = "xl/sharedStrings.xml"
    if name not in archive.namelist():
        return []
    root = ET.fromstring(archive.read(name))
    strings: list[str] = []
    for item in root.findall(f"{{{MAIN_NS}}}si"):
        strings.append("".join(node.text or "" for node in item.iter(f"{{{MAIN_NS}}}t")))
    return strings


def workbook_sheets(archive: zipfile.ZipFile) -> list[tuple[str, str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        rel.attrib["Id"]: rel.attrib["Target"]
        for rel in relationships.findall(f"{{{PKG_REL_NS}}}Relationship")
    }
    result: list[tuple[str, str]] = []
    for sheet in workbook.findall(f".//{{{MAIN_NS}}}sheet"):
        relationship_id = sheet.attrib.get(f"{{{REL_NS}}}id")
        target = targets.get(relationship_id or "", "")
        if not target:
            continue
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        result.append((sheet.attrib.get("name", "Sheet"), target))
    return result


def xlsx_rows(archive: zipfile.ZipFile, sheet_path: str, strings: list[str]):
    with archive.open(sheet_path) as handle:
        for _event, element in ET.iterparse(handle, events=("end",)):
            if element.tag != f"{{{MAIN_NS}}}row":
                continue
            values: dict[int, object] = {}
            for cell in element.findall(f"{{{MAIN_NS}}}c"):
                index = column_index(cell.attrib.get("r", "A1"))
                cell_type = cell.attrib.get("t")
                if cell_type == "inlineStr":
                    value = "".join(node.text or "" for node in cell.iter(f"{{{MAIN_NS}}}t"))
                else:
                    value_node = cell.find(f"{{{MAIN_NS}}}v")
                    value = value_node.text if value_node is not None else ""
                    if cell_type == "s" and value:
                        try:
                            value = strings[int(value)]
                        except (ValueError, IndexError):
                            pass
                values[index] = value
            width = max(values, default=-1) + 1
            yield [values.get(index, "") for index in range(width)]
            element.clear()


def profile_xlsx(path: Path, max_rows: int) -> dict:
    sheets: list[dict] = []
    with zipfile.ZipFile(path) as archive:
        strings = shared_strings(archive)
        for name, target in workbook_sheets(archive):
            if target not in archive.namelist():
                sheets.append({"name": name, "status": "parse_failed", "error": f"Missing {target}"})
                continue
            result = summarize_rows(xlsx_rows(archive, target, strings), max_rows)
            result.update({"name": name, "status": "complete"})
            sheets.append(result)
    return {"sheet_count": len(sheets), "sheets": sheets}


def profile_file(path: Path, max_rows: int) -> dict:
    suffix = path.suffix.lower()
    base = {"path": str(path), "extension": suffix, "status": "complete"}
    try:
        if suffix in {".csv", ".tsv"}:
            base["profile"] = profile_csv(path, max_rows)
        elif suffix in {".json", ".jsonl"}:
            base["profile"] = profile_json(path, max_rows)
        elif suffix in {".xlsx", ".xlsm"}:
            base["profile"] = profile_xlsx(path, max_rows)
        else:
            base["status"] = "not_applicable"
    except Exception as exc:  # input files can be malformed in many ways
        base["status"] = "parse_failed"
        base["error"] = f"{type(exc).__name__}: {exc}"
    return base


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output")
    parser.add_argument("--max-rows", type=int, default=100000)
    args = parser.parse_args()

    manifest_path = Path(args.manifest).expanduser().resolve()
    with manifest_path.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    files = manifest.get("files", [])
    profiles = []
    for record in files:
        path = Path(record.get("path", ""))
        if path.suffix.lower() in TABULAR_EXTENSIONS:
            profile = profile_file(path, args.max_rows)
            profile["module_id"] = record.get("module_id")
            profiles.append(profile)

    payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "manifest": str(manifest_path),
        "profiles": profiles,
    }
    output = Path(args.output).expanduser().resolve() if args.output else manifest_path.with_name("data-profile.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    failed = sum(item["status"] == "parse_failed" for item in profiles)
    print(f"Profiled {len(profiles)} tabular files ({failed} parse failures)")
    print(output)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
