import asyncio
import sys
from unittest.mock import Mock

import httpx

from debbugs_graphql import __main__
from debbugs_graphql.client import client
from debbugs_graphql.main import app
from debbugs_graphql.schema_graphql import Query, Status, schema


def post_graphql(query, variables=None):
    async def post():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://asgi.test",
        ) as api:
            return await api.post(
                "/graphql", json={"query": query, "variables": variables or {}}
            )

    return asyncio.run(post())


def test_graphql_http_preserves_legacy_queries_and_supports_ordered_results(
    mock_post, soap_response
):
    post = mock_post(soap_response)

    response = post_graphql(
        """
            query Check($numbers: [Int!]!) {
              status(bugnumber: 7) { bugNum done }
              statuses(bugnumbers: $numbers) { bugNum }
              statusResults(bugnumbers: $numbers) { bugNum tags }
            }
        """,
        {"numbers": [7, 404, 42, 7]},
    )
    assert response.status_code == 200
    assert response.json() == {
        "data": {
            "status": {"bugNum": 7, "done": "Example Maintainer"},
            "statuses": [{"bugNum": 42}, {"bugNum": 7}],
            "statusResults": [
                {"bugNum": 7, "tags": None},
                None,
                {"bugNum": 42, "tags": ["patch", "confirmed"]},
                {"bugNum": 7, "tags": None},
            ],
        }
    }
    assert post.call_count == 3


def test_duplicate_status_results_are_equal_but_independent(mock_post, soap_response):
    mock_post(soap_response)
    model = client.get_status(42)

    first, missing, second, third = Query().status_results([42, 404, 42, 42])
    assert missing is None
    for status in (first, second, third):
        assert status == Status.from_pydantic(model)
    assert first is not second is not third is not first

    first.tags.append("changed")
    first.found_versions.clear()
    second.fixed_date.append(0)
    second.subject = "changed"
    assert third == Status.from_pydantic(model)


def test_graphql_empty_batch_requires_no_upstream():
    response = post_graphql("{ statusResults(bugnumbers: []) { bugNum } }")
    assert response.status_code == 200
    assert response.json() == {"data": {"statusResults": []}}


def test_graphql_upstream_error_is_not_reported_as_a_missing_bug(mock_post):
    mock_post(b"upstream detail not intended for callers", code=502)
    result = schema.execute_sync("{ statusResults(bugnumbers: [42]) { bugNum } }")
    assert result.data is None
    assert [error.message for error in result.errors] == ["Debbugs returned HTTP 502"]


def test_cli_forwards_bind_and_reload_options(monkeypatch):
    run = Mock()
    monkeypatch.setattr(__main__.uvicorn, "run", run)
    monkeypatch.setattr(
        sys,
        "argv",
        ["debbugs-graphql", "--host", "0.0.0.0", "--port", "9000", "--reload"],
    )
    __main__.main()
    run.assert_called_once_with(
        "debbugs_graphql.main:app", host="0.0.0.0", port=9000, reload=True
    )
