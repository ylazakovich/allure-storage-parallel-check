#!/usr/bin/env python3
"""Check the evidence of one run against the acceptance criteria.

Usage: verify.py <evidence-dir>

Env: ALLURE_STORAGE_TOKEN (required), ALLURE_VIEW_USER / ALLURE_VIEW_PASSWORD (optional,
basic auth of the proxy in front of report pages; without them the file check is skipped).

Reports by label: base, p1, p2 and after go to project A; p3 goes to project B.
p1, p2 and p3 are published at the same time.
"""
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PLUGIN = "classic"
rows: list[tuple[str, str, str]] = []


def record(status: str, name: str, detail: str) -> None:
    rows.append((status, name, detail))


def check(name: str, ok: bool, detail: str) -> None:
    record("PASS" if ok else "FAIL", name, detail)


def fetch(url: str, headers: dict) -> bytes:
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main() -> None:
    evidence_dir = Path(sys.argv[1])
    reports = {p.stem: json.loads(p.read_text()) for p in evidence_dir.rglob("*.json")}
    expected = ["base", "p1", "p2", "p3", "after"]
    missing = [label for label in expected if label not in reports]
    check("1. All five reports are published", not missing,
          "all present" if not missing else f"no evidence for: {', '.join(missing)}")
    if missing:
        finish()

    uuid = {label: reports[label]["uuid"] for label in expected}
    seen = {label: set(reports[label]["seen"]) for label in expected}
    name_of = {value: key for key, value in uuid.items()}

    def names(ids) -> str:
        return ", ".join(sorted(name_of.get(i, i[:8]) for i in ids)) or "nothing"

    # 2. The three parallel publishes really overlapped in time.
    parallel = ["p1", "p2", "p3"]
    start = max(reports[label]["started"] for label in parallel)
    end = min(reports[label]["finished"] for label in parallel)
    spans = "; ".join(f"{label} {reports[label]['finished'] - reports[label]['started']:.0f}s" for label in parallel)
    check("2. p1, p2 and p3 ran at the same time", end > start,
          f"common window {end - start:.1f}s ({spans})")

    # 3-4. Projects do not see each other.
    project_a = {uuid["base"], uuid["p1"], uuid["p2"], uuid["after"]}
    check("3. Report of the other project (p3) sees nothing of project A", not (seen["p3"] & project_a),
          f"p3 saw: {names(seen['p3'])}")
    leaked = [label for label in ("base", "p1", "p2", "after") if uuid["p3"] in seen[label]]
    check("4. Reports of project A do not see p3", not leaked,
          "none saw p3" if not leaked else f"saw p3: {', '.join(leaked)}")

    # 5. A report published earlier is the parent of both parallel ones.
    check("5. p1 and p2 both see the earlier report (base)",
          uuid["base"] in seen["p1"] and uuid["base"] in seen["p2"],
          f"p1 saw: {names(seen['p1'])}; p2 saw: {names(seen['p2'])}")

    # 6. Nothing is lost: the next run sees both parallel reports.
    need = {uuid["base"], uuid["p1"], uuid["p2"]}
    check("6. The next run (after) sees base, p1 and p2", need <= seen["after"],
          f"after saw: {names(seen['after'])}")

    # 7. Server-side history holds exactly the expected reports per project.
    token = os.environ["ALLURE_STORAGE_TOKEN"]
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(reports["base"]["remote_href"]))
    api = {"Authorization": f"Bearer {token}"}
    for project, labels in (("a", ["base", "p1", "p2", "after"]), ("b", ["p3"])):
        repo = reports[labels[0]]["storage_repo"]
        query = urllib.parse.urlencode({"repo": repo, "branch": "main", "limit": 50})
        payload = json.loads(fetch(f"{origin}/api/history?{query}", api))
        points = payload["history"] if isinstance(payload, dict) else payload
        got = {point["uuid"] for point in points}
        want = {uuid[label] for label in labels}
        check(f"7{project}. Server history of project {project.upper()} is exactly {', '.join(labels)}",
              got == want, f"server returned: {names(got)}")

    # 8. Files of every report are intact on the server.
    user, password = os.environ.get("ALLURE_VIEW_USER"), os.environ.get("ALLURE_VIEW_PASSWORD")
    if user and password:
        view = {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}
        total, bad = 0, []
        for label in expected:
            for path, digest in reports[label]["sample"].items():
                total += 1
                try:
                    body = fetch(f"{origin}/{uuid[label]}/{PLUGIN}/{path}", view)
                    if hashlib.sha256(body).hexdigest() != digest:
                        bad.append(f"{label}:{path} differs")
                except urllib.error.HTTPError as error:
                    bad.append(f"{label}:{path} HTTP {error.code}")
        check("8. Sampled files on the server match what each job built", not bad,
              f"{total} files compared, {len(bad)} mismatched" + (f": {'; '.join(bad[:5])}" if bad else ""))
    else:
        record("SKIP", "8. Sampled files on the server match what each job built", "no view credentials")

    # Observation, not a criterion: do two overlapping reports of one project see each other?
    record("INFO", "p2 sees p1 / p1 sees p2 (published at the same time)",
           f"{'yes' if uuid['p1'] in seen['p2'] else 'no'} / {'yes' if uuid['p2'] in seen['p1'] else 'no'}")
    sizes = "; ".join(f"{label} {reports[label]['bytes'] / 1e6:.0f} MB, {reports[label]['files']} files"
                      for label in expected)
    record("INFO", "Report sizes", sizes)
    finish()


def finish() -> None:
    lines = ["| Result | Criterion | Detail |", "|---|---|---|"]
    lines += [f"| {status} | {name} | {detail} |" for status, name, detail in rows]
    text = "\n".join(lines)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## Parallel publish check\n\n" + text + "\n")
    sys.exit(1 if any(status == "FAIL" for status, _, _ in rows) else 0)


if __name__ == "__main__":
    main()
