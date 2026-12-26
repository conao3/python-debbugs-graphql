# CI execution time

One opportunity in .github/workflows/ci.yml. Enable `cache: pip` and
`cache-dependency-path: pyproject.toml` under actions/setup-python to reuse
downloaded dependencies across fresh runners. Median paired install savings
in this VM are 3.251 seconds before cache restore and save costs.

| Pair | Empty cache (s) | Reused cache (s) | Saved (s) |
| --- | ---: | ---: | ---: |
| 1 | 18.015 | 10.358 | 7.657 |
| 2 | 14.058 | 10.807 | 3.251 |
| 3 | 14.309 | 12.195 | 2.114 |

Each pair uses a separate initially empty pip cache and two fresh virtual
environments on Cloud Python 3.12.14. Only pip wall time counts. CI uses
Python 3.14. Confirm positive net savings on hosted runners before adoption.
Queue time, environment creation and GitHub cache transfers are excluded.

```bash
for i in 1 2 3; do
  for mode in cold warm; do
    python3 -m venv /tmp/ci26899-$i-$mode
    time /tmp/ci26899-$i-$mode/bin/python -m pip install --cache-dir /tmp/ci26899-cache-$i -q -e '.[dev]' --disable-pip-version-check
  done
done
```

The single job installs once and runs pytest once. Ref-based cancellation and
a 15-minute timeout cover PRs. No Nix, Cargo, forced single-job build,
duplicate build or source-built CI tool appears. Both actions use release
tags matching actions.lock (checkout v7.0.1 and setup-python v7.1.0).
No workflow or lock update required.
