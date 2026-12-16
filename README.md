<p align="center"><img src="docs/assets/banner.png" alt="debbugs-graphql: Query Debbugs bug reports with a GraphQL API" width="880"></p>

<p align="center"><strong>Query Debbugs bug reports with a GraphQL API</strong></p>

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/github/license/conao3/python-debbugs-graphql" alt="License"></a> <a href="https://github.com/conao3/python-debbugs-graphql/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-debbugs-graphql?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#example-queries">Example Queries</a> | <a href="#license">License</a></p>

<h1>debbugs-graphql</h1>

A GraphQL API server for the Debbugs bug tracking system. This project provides a modern GraphQL interface to query bug information from Debbugs instances like debbugs.gnu.org.

## Overview

debbugs-graphql wraps the Debbugs SOAP API with a GraphQL layer, making it easier to query bug statuses using standard GraphQL queries. Built with Strawberry GraphQL and FastAPI, it offers a familiar developer experience with an interactive GraphQL playground.

## Features

- Query single or multiple bug statuses in one request, with optional position-matched results
- Full bug metadata including severity, tags, versions, and more
- Interactive GraphQL playground at `/graphql`
- Type-safe schema with Pydantic models

## Requirements

- Python 3.11 or later

## Installation

```bash
pip install -e .
```

For development:

```bash
pip install -e ".[dev]"
```

## Usage

Start the server:

```bash
debbugs-graphql
```

Options:

```
--host      Host to bind to (default: 127.0.0.1)
--port      Port to listen on (default: 8000)
--reload    Enable auto-reload for development
```

Once running, open http://localhost:8000/graphql in your browser to access the GraphQL playground.

## Example Queries

Get a single bug status:

```graphql
query {
  status(bugnumber: 12345) {
    bugNum
    subject
    severity
    package
    originator
    pending
    done
    tags
  }
}
```

Get multiple bug statuses:

```graphql
query {
  statuses(bugnumbers: [12345, 12346, 12347]) {
    bugNum
    subject
    severity
    package
  }
}
```

The existing `statuses` field returns available bugs in the tracker's response order.
When positions matter, use `statusResults` instead. It returns one entry per supplied bug
number in input order, repeats entries for duplicate numbers, and returns `null` for
numbers the tracker did not return:

```graphql
query {
  statusResults(bugnumbers: [12345, 12346, 12345]) {
    bugNum
    subject
  }
}
```

An empty batch returns `[]` without contacting Debbugs. Bug numbers must be positive
32-bit integers. `status` still reports an error if the tracker does not return the
requested bug. Upstream failures are reported as errors, not as missing bugs.
SOAP requests use a 15-second connection and read timeout.

## Available Fields

The `Status` type includes:

| Field | Description |
|-------|-------------|
| `bugNum` | The bug number |
| `subject` | Subject/title of the bug report |
| `severity` | Bug severity level |
| `package` | Package name |
| `source` | Source package name |
| `originator` | Submitter of the bug report |
| `owner` | Person responsible for fixing |
| `done` | Maintainer who closed the bug (empty if open) |
| `pending` | Either "pending" or "done" |
| `date` | Date of bug creation |
| `lastModified` | Date of last update |
| `forwarded` | URL or email where bug was forwarded |
| `mergedwith` | Bugs this was merged with |
| `blockedby` | Bugs blocking this one |
| `blocks` | Bugs this one blocks |
| `tags` | Bug tags |
| `archived` | Whether the bug is archived |
| `affects` | Affected package names |
| `summary` | Arbitrary summary text |
| `fixedVersions` | Versions where the bug is fixed |
| `foundVersions` | Versions where the bug was found |

## Testing

After installing the development dependencies, run `python -m pytest` from the
repository root. The tests use synthetic SOAP responses and send GraphQL requests to
the app in-process; they do not contact a Debbugs server.

## License

Apache License 2.0
