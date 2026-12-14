#!/usr/bin/env python3
"""Delete from the storage every report listed in the evidence files.

Usage: cleanup.py <evidence-dir>
Env: ALLURE_STORAGE_TOKEN
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def main() -> None:
    token = os.environ["ALLURE_STORAGE_TOKEN"]
    failed = 0
    for path in sorted(Path(sys.argv[1]).rglob("*.json")):
        report = json.loads(path.read_text())
        origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(report["remote_href"]))
        request = urllib.request.Request(
            f"{origin}/api/report/{report['uuid']}/delete", method="POST",
            headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                print(f"{report['label']}: deleted ({response.status})")
        except urllib.error.HTTPError as error:
            failed += error.code != 404
            print(f"{report['label']}: HTTP {error.code}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
