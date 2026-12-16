import pydantic


class Status(pydantic.BaseModel):
    affects: str | None = pydantic.Field(
        None, description="Packagenames, see 'affects'-field in control-BTS manual"
    )
    archived: int = pydantic.Field(..., description="The bug is archived or not")
    blockedby: str | None = pydantic.Field(
        None, description="Bugreports this bug is blocked by"
    )
    blocks: str | None = pydantic.Field(None, description="Bugreports this bug blocks")
    bug_num: int = pydantic.Field(..., description="The bugnumber")
    date: int = pydantic.Field(..., description="Date of bug creation")
    done: str = pydantic.Field(
        "",
        description="Maintainer who closed the bug, or empty string if it's not closed",
    )
    fixed_versions: list[str] | None = pydantic.Field(
        None, description="Version Numbers, can be empty even if the bug is fixed"
    )
    forwarded: str | None = pydantic.Field(
        None, description="some URL, sometimes an email address"
    )
    found_versions: list[str] | None = pydantic.Field(
        None, description="Version Numbers"
    )
    last_modified: int = pydantic.Field(..., description="Date of last update")
    location: str = pydantic.Field(..., description="Always 'db-h' or 'archive'")
    mergedwith: str | None = pydantic.Field(
        None, description="The bugs this bug was merged with"
    )
    msgid: str = pydantic.Field(..., description="Message ID of the bugreport")
    originator: str = pydantic.Field(..., description="Submitter of the bugreport")
    owner: str | None = pydantic.Field(
        None, description="default: empty, otherwise: who is responsible for fixing"
    )
    package: str = pydantic.Field(..., description="Package of the Bugreport")
    pending: str = pydantic.Field(..., description="Either 'pending' or 'done'")
    severity: str = pydantic.Field(..., description="Severity of the bugreport")
    source: str = pydantic.Field(..., description="Source package of the Bugreport")
    subject: str = pydantic.Field(..., description="Subject/Title of the bugreport")
    summary: str | None = pydantic.Field(None, description="Arbitrary text")
    tags: list[str] | None = pydantic.Field(None, description="Tags of the bugreport")
    unarchived: str | None = pydantic.Field(
        None, description="Has the bug been unarchived and can be archived again"
    )
    rest_attrs: str = pydantic.Field(..., description="unknown attrs")

    # Don't use the ones below
    log_modified: int
    keywords: str | None = None
    fixed_date: list[int] | None = None
    found_date: list[str] | None = None
    id: int
    found: str | None = None  # dict[str, bool]
    fixed: int | None = None
