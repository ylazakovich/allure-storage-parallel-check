# allure-storage-parallel-check

A throwaway project that checks one thing: when several CI jobs publish Allure 3 reports to
one [allure-report-storage](https://github.com/allure-framework/allure-report-storage) server
at the same time, projects stay isolated, no report is lost and no file is damaged.

## What a run does

The storage keys history by project (repository name) and branch. One workflow run publishes
five synthetic reports to two fresh projects, A and B:

| Report | Project | When |
|---|---|---|
| `base` | A | first, alone |
| `p1`, `p2` | A | together, started at the same moment |
| `p3` | B | together with `p1` and `p2` |
| `after` | A | last, alone |

Each report has 1000 tests by default, each with a random 48 KB attachment — about 50 MB.

## Criteria

"Sees" means: the report was built with that earlier run in its history.

1. All five reports are published. `allure generate` can log an upload error and still exit
   with 0, so the `published` flag in `summary.json` is checked, not the exit code.
2. `p1`, `p2` and `p3` really ran at the same time, by their recorded start and end.
3. `p3` sees nothing of project A.
4. No report of project A sees `p3`.
5. `p1` and `p2` both see `base`.
6. `after` sees `base`, `p1` and `p2`: nothing was lost.
7. The server's own history holds exactly `base, p1, p2, after` for A and exactly `p3` for B.
8. A sample of files of every report, fetched back from the server, matches by SHA-256 what
   the job built.

Reported but not a criterion: whether `p1` and `p2` see each other. The CLI reads history
when it starts and publishes when it ends, so two reports that overlap do not.

Not covered here: server logs, restarts, memory and disk. Look at them on the host.

## Running

Repository secrets:

- `ALLURE_STORAGE_TOKEN` — a publishing token of the storage.
- `ALLURE_VIEW_USER`, `ALLURE_VIEW_PASSWORD` — optional, basic auth of a proxy in front of
  report pages. Without them criterion 8 is skipped.

Start the `parallel-publish-check` workflow by hand. Inputs set the number of tests, the
attachment size and whether the reports are kept; by default the last job deletes them.
The result table is in the run summary.

Locally, one report:

```bash
npm ci
REPORT_LABEL=base STORAGE_REPO=my-check-a ALLURE_STORAGE_TOKEN=<token> ./scripts/publish.sh
```
