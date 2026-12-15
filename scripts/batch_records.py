#!/usr/bin/env python3
"""Plan semantic-label batches and reconcile reviewed records by ID and fingerprint."""

import argparse
import hashlib
import json
from pathlib import Path


def load_rows(path):
    records = {}
    with Path(path).open(encoding="utf-8-sig") as stream:
        for n, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            ident = record.get("id") if isinstance(record, dict) else None
            if not isinstance(ident, str) or not ident.strip() or ident in records:
                raise ValueError(f"{path}:{n}: missing or duplicate record ID")
            records[ident] = record
    return records


def to_line(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def write_rows(path, records):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in records:
            stream.write(to_line(row))


def fingerprint(row, rules):
    return hashlib.sha256(to_line([rules, row["text"], row.get("context", {})]).encode("utf-8")).hexdigest()


def valid_result(row):
    status = row.get("status")
    labels = row.get("labels")
    return (status in {"coded", "no_signal", "not_applicable"} and isinstance(labels, list)
            and all(isinstance(label, str) and label.strip() for label in labels)
            and len(set(labels)) == len(labels) and bool(labels) == (status == "coded"))


def plan(args):
    source = load_rows(args.records)
    cached = load_rows(args.reuse) if args.reuse else {}
    expected, pending, reused = {}, [], []
    for ident, row in source.items():
        if not isinstance(row.get("text"), str) or not isinstance(row.get("context", {}), dict):
            raise ValueError(f"{ident}: use a string text and an optional semantic context object")
        digest = fingerprint(row, args.rules_key)
        expected[ident] = digest
        prior = cached.get(ident)
        if prior and prior.get("digest") == digest and valid_result(prior):
            reused.append(prior)
        else:
            pending.append({"id": ident, "digest": digest, "text": row["text"], "context": row.get("context", {})})
    destination = Path(args.output_dir)
    destination.mkdir(parents=True, exist_ok=False)
    write_rows(destination / "reused.jsonl", reused)
    batches = 0
    batch, characters = [], 0
    for item in pending:
        size = len(to_line(item))
        if batch and (len(batch) == args.max_rows or characters + size > args.max_chars):
            batches += 1
            write_rows(destination / f"pending-{batches:04d}.jsonl", batch)
            batch, characters = [], 0
        batch.append(item)
        characters += size
    if batch:
        batches += 1
        write_rows(destination / f"pending-{batches:04d}.jsonl", batch)
    state = {"rules_key": args.rules_key, "expected": expected, "total": len(expected),
             "pending": len(pending), "reused": len(reused), "batches": batches}
    (destination / "manifest.json").write_text(to_line(state), encoding="utf-8")
    print(f"{len(expected)} records, {len(reused)} reused, {len(pending)} pending in {batches} batches")


def merge(args):
    directory = Path(args.plan_dir)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    expected = manifest["expected"]
    results = {}
    for path in [directory / "reused.jsonl", *args.results]:
        for ident, row in load_rows(path).items():
            if ident not in expected or row.get("digest") != expected[ident] or not valid_result(row):
                raise ValueError(f"{path}: stale, out-of-scope, or incomplete result for {ident}")
            if ident in results and results[ident] != row:
                raise ValueError(f"{path}: conflicting results for {ident}")
            results[ident] = row
    missing = expected.keys() - results.keys()
    if missing:
        raise ValueError(f"{len(missing)} records still unreviewed; examples: {', '.join(sorted(missing)[:8])}")
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rows(path, [results[ident] for ident in expected])
    print(f"{len(results)} results reconciled")


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("use a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    packing = sub.add_parser("plan")
    packing.add_argument("records")
    packing.add_argument("--rules-key", required=True)
    packing.add_argument("--reuse")
    packing.add_argument("--output-dir", required=True)
    packing.add_argument("--max-rows", type=positive_int, default=100)
    packing.add_argument("--max-chars", type=positive_int, default=24000)
    joining = sub.add_parser("merge")
    joining.add_argument("plan_dir")
    joining.add_argument("--results", action="append", default=[])
    joining.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        (plan if args.operation == "plan" else merge)(args)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
