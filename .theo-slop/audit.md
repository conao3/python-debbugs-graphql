# Stage 1 audit

Full review of all five source modules, three test modules and the XML fixture listed in audit.json. Findings require independent verification before changes.

## 1. SOAP map validation

`src/debbugs_graphql/client.py:157-174`

A 200 SOAP Body containing <get_statusResponse><return>broken</return></get_statusResponse> produces [None] for get_status_results([42]). The item search matches nothing, so malformed upstream data looks like an absent bug. Check the map structure and reject unexpected non-whitespace content while preserving an empty return element and nil values.

## 2. False positives in three error cases

`tests/test_client.py:170-196`

Each invalid base64 value is the sole subject field of an incomplete status. Missing required fields produce the same error even if decoding is bypassed. All 12 response error cases pass with the mutation below. Replace only the subject in an otherwise valid fixture and verify a valid encoded control succeeds.

## 3. Unused sample type

`src/debbugs_graphql/schema_graphql.py:9-21`

Book.get_books returns a fixed novel. No repository caller references the sample and the generated schema excludes Book. Check external Python imports before removal.

## 4. Repeated model conversion

`src/debbugs_graphql/schema_graphql.py:50-55`

The client maps each bug number to one model, but the resolver converts that model again for each duplicate position. See 10wh.md for measured query costs and a resolver-local alternative.

## In-memory mutation check

```sh
python -B -c 'import pytest; from debbugs_graphql import client; client._text=lambda field: field.text; raise SystemExit(pytest.main(["-q","tests/test_client.py","-k","response_errors"]))'
```

## Other checks

No wholly vacuous tests, redundant wrappers, code-restating comments or fixed sleeps identified. Deprecated fields remain in the GraphQL contract. The single-status client checks the returned number and raises on absence.

All 32 cases passed in each of ten fresh processes. No flake observed. See baseline.json for elapsed seconds and api-surface.before.txt for the public contract.
