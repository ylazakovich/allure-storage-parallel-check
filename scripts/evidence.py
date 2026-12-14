#!/usr/bin/env python3
"""Record what one publish produced: report id, the previous runs it saw, timings, file hashes.

Usage: evidence.py <label> <storage-repo> <started> <finished>

Fails when the report was not published: `allure generate` can log an upload error and
still exit with 0, so the published flag is checked here.
"""
import hashlib
import json
import sys
from pathlib import Path

PLUGIN = "classic"
SAMPLE_ATTACHMENTS = 40


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    label, storage_repo, started, finished = sys.argv[1:5]
    # With a single plugin the CLI writes the report straight into the output directory.
    report = Path("out") / PLUGIN
    if not report.is_dir():
        report = Path("out")
    summary = json.loads((report / "summary.json").read_text())

    if summary.get("published") is not True or not summary.get("remoteHref"):
        sys.exit(f"FAIL: report {label} was not published (published={summary.get('published')!r})")

    files = sorted(p for p in report.rglob("*") if p.is_file())
    attachments = [p for p in files if "attachments" in p.parts]
    step = max(1, len(attachments) // SAMPLE_ATTACHMENTS)
    sample = attachments[::step][:SAMPLE_ATTACHMENTS]
    sample += [p for p in files if p.name in ("tree.json", "charts.json") and p.parent.name == "widgets"]

    history_dir = report / "data" / "history"
    seen = sorted(p.stem for p in history_dir.glob("*.json")) if history_dir.is_dir() else []

    evidence = {
        "label": label,
        "storage_repo": storage_repo,
        "uuid": summary["meta"]["reportId"],
        "remote_href": summary["remoteHref"],
        "started": float(started),
        "finished": float(finished),
        "seen": seen,
        "tests": summary["stats"]["total"],
        "files": len(files),
        "bytes": sum(p.stat().st_size for p in files),
        "sample": {p.relative_to(report).as_posix(): sha256(p) for p in sample},
    }
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence", f"{label}.json").write_text(json.dumps(evidence, indent=1))
    print(f"{label}: uuid={evidence['uuid']} files={evidence['files']} "
          f"size={evidence['bytes'] / 1e6:.1f}MB took={evidence['finished'] - evidence['started']:.1f}s "
          f"saw {len(seen)} previous run(s)")


if __name__ == "__main__":
    main()
