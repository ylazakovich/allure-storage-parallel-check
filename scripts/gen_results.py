#!/usr/bin/env python3
"""Generate synthetic Allure results: N tests, each with one random binary attachment.

Usage: gen_results.py <out-dir> <tests> <attachment-kb>

Test names and history ids are the same in every run, so runs of one project line up
in history. Attachment bytes are random, so every report has unique content and a file
that lands in the wrong report is detectable by its hash.
"""
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

SUITES = 20
FAIL_EVERY = 50


def main() -> None:
    out = Path(sys.argv[1])
    tests = int(sys.argv[2])
    attachment_bytes = int(sys.argv[3]) * 1024
    out.mkdir(parents=True, exist_ok=True)
    clock = int(time.time() * 1000)

    for index in range(tests):
        suite = f"Suite{index % SUITES:02d}"
        method = f"case{index:05d}"
        full_name = f"com.example.load.{suite}.{method}"
        failed = index % FAIL_EVERY == 0
        test_uuid = str(uuid.uuid4())
        source = f"{uuid.uuid4()}-attachment.bin"
        (out / source).write_bytes(os.urandom(attachment_bytes))
        start = clock + index * 10
        body = {
            "uuid": test_uuid,
            "historyId": hashlib.md5(full_name.encode()).hexdigest(),
            "name": f"Case {index:05d}",
            "fullName": full_name,
            "status": "failed" if failed else "passed",
            "stage": "finished",
            "start": start,
            "stop": start + 8,
            "steps": [{"name": "Do the work", "status": "failed" if failed else "passed",
                       "stage": "finished", "start": start, "stop": start + 8}],
            "attachments": [{"name": "Payload", "source": source, "type": "application/octet-stream"}],
            "labels": [
                {"name": "parentSuite", "value": "Parallel publish check"},
                {"name": "suite", "value": suite},
                {"name": "package", "value": "com.example.load"},
                {"name": "testClass", "value": f"com.example.load.{suite}"},
                {"name": "testMethod", "value": method},
                {"name": "framework", "value": "synthetic"},
            ],
        }
        if failed:
            body["statusDetails"] = {"message": "AssertionError: synthetic failure", "trace": "at synthetic"}
        (out / f"{test_uuid}-result.json").write_text(json.dumps(body))

    print(f"generated {tests} tests, {tests * attachment_bytes / 1e6:.1f} MB of attachments in {out}")


if __name__ == "__main__":
    main()
