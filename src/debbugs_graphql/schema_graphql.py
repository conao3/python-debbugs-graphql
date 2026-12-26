from __future__ import annotations

import copy

import strawberry
import strawberry.experimental.pydantic

from . import client, types


@strawberry.type
class Book:
    title: str
    author: str

    @classmethod
    def get_books(cls):
        return [
            Book(
                title="The Great Gatsby",
                author="F. Scott Fitzgerald",
            ),
        ]


@strawberry.experimental.pydantic.type(model=types.Status, all_fields=True)
class Status:
    log_modified: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    keywords: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    fixed_date: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    found_date: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    id: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    found: strawberry.auto = strawberry.field(deprecation_reason="deprecated")
    fixed: strawberry.auto = strawberry.field(deprecation_reason="deprecated")


def _copy_status(status: Status) -> Status:
    """Copy a converted status so that duplicates do not share mutable lists."""
    duplicate = copy.copy(status)
    for name, value in vars(status).items():
        if isinstance(value, list):
            setattr(duplicate, name, value.copy())
    return duplicate


@strawberry.type
class Query:
    @strawberry.field
    def status(self, bugnumber: int) -> Status:
        res = client.client.get_status(bugnumber)
        return Status.from_pydantic(res)

    @strawberry.field
    def statuses(self, bugnumbers: list[int]) -> list[Status]:
        res = client.client.get_statuses(bugnumbers)
        return [Status.from_pydantic(x) for x in res]

    @strawberry.field(
        description="Return one result per bug number, with null for missing bugs."
    )
    def status_results(self, bugnumbers: list[int]) -> list[Status | None]:
        results = client.client.get_status_results(bugnumbers)
        # Duplicate positions share one model, so convert it once and copy it after that.
        converted: dict[int, Status] = {}
        statuses: list[Status | None] = []
        for result in results:
            if result is None:
                statuses.append(None)
            elif (status := converted.get(id(result))) is not None:
                statuses.append(_copy_status(status))
            else:
                converted[id(result)] = status = Status.from_pydantic(result)
                statuses.append(status)
        return statuses


schema = strawberry.Schema(query=Query)
