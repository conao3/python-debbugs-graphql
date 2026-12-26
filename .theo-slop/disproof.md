# Independent disproof

Reviewed 69acf4e0c7ac291b174c8e0b69a8bb2d3860a33d. Baseline pytest passed all 32 cases. Of four audit findings, three survived, zero were disproved and one was vetoed.

## 1. SOAP map validation (survived)

`src/debbugs_graphql/client.py:157-174`

With a mocked HTTP 200 SOAP envelope, both text (broken) and an unexpected child (<junk/>) inside return produced [None] from get_status_results([42]) and GraphQL statusResults with a null entry and no errors. The wildcard item search silently skips both. An empty item did raise the expected protocol error. README promises errors for upstream failures. Reject malformed map content without exposing raw data. Preserve whitespace, empty return, nil items and values, and both qualified and unqualified items in the fixture.

## 2. False positives in three error cases (survived)

`tests/test_client.py:170-196`

All 32 tests passed even when an in-memory wrapper around _text returned the raw text on ValueError, including binascii.Error. Each bad subject alone lacks required fields such as bug_num and date, so model validation masks the regression. Replacing only bug 42's subject in the full XML fixture made A, caf\u00e9 (the actual accented character) and !@#$ raise the sanitized invalid status error, while bypassing decoding accepted all three. T0s= decoded to OK. Use that positive control and complete statuses for the three negative cases. Keep the separate incomplete-model case.

## 3. Unused sample type (vetoed)

`src/debbugs_graphql/schema_graphql.py:9-21`

Book is absent from schema.get_type_by_name and has no repository consumer outside its definition. But the Python import from debbugs_graphql.schema_graphql works and Book.get_books() returns The Great Gatsby. The API snapshot lists both. Deletion breaks that import regardless of SDL visibility. Retain both symbols.

## 4. Repeated model conversion (survived)

`src/debbugs_graphql/schema_graphql.py:50-55`

Client.get_status_results maps duplicate positions to one model. Query.status_results converts every hit separately. Direct Python calls with [42, 42] returned distinct Status objects and distinct tags lists. Reusing the same mutable output as in Stage 1 would break this isolation. Only the duplicate-heavy conversion saving survives. Preserve independent objects and list fields, ordering, missing positions, all deprecated fields and per-call scope. Leave tracker-ordered statuses alone.

### Conversion benchmark

Python 3.12.14, Strawberry 0.347.3, Pydantic 2.14.4. Timed schema.execute_sync with perf_counter_ns using the 10wh.md query and mocked fixture transport. Compared current conversion with a fresh model-identity cache per resolver invocation (one field per execution). On repeat hits the in-memory converter shallow-copied the converted object and copied every list in vars(), retaining the original model reference. Checked every bugNum and tags position against expected output after timing.

After one warm-up pair per size, 12 pairs alternated AB and BA. For [7, 404, 42, 7] repeated 500 times the geometric mean ratio was 4.59x (lower endpoint of paired log-ratio 95% t interval 3.95x). One repetition gave 1.10x (lower endpoint 0.92x), below threshold. No claim for ordinary batches or live network latency.

## Additional checks

The separate ci-wins.md lead does not qualify. Median paired install ratio is 14.058 / 10.807 = 1.30x before cache transfers on Python 3.12. CI uses 3.14 and installs once. Both action tags match actions.lock. No workflow change. No victim sleeps found. Retain the 15-second request timeout.
