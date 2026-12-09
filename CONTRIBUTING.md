# Contributing to use-notify

Thanks for helping improve `use-notify`. This project uses [uv](https://docs.astral.sh/uv/) for dependency management and [pytest](https://docs.pytest.org/) for testing.

## Requirements

- Python 3.8 or newer (the package supports `>=3.8,<4.0`; CI runs 3.8, 3.9 and 3.10)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) installed

## Setup

Sync the project and its dev dependency group:

```sh
make install
```

This runs `uv sync --group dev`, which creates `.venv` and installs the runtime and dev dependencies.

## Development workflow

Run the full local checks before opening a pull request:

```sh
make lint
make test
make coverage
```

- `make lint` runs `isort --check`, `black --check`, and `flake8 src tests`.
- `make test` runs `pytest -v tests`.
- `make coverage` runs the tests under coverage and prints the report. The project enforces `fail_under = 95`; new code needs tests.

To apply formatting instead of only checking it:

```sh
make format
```

## Pull requests

- Branch from `main` and open a pull request against `main`; do not push to `main` directly.
- Keep changes focused and match the existing code style (`black` and `isort` with a line length of 100).
- Describe what changed, link the related issue, and list the verification commands you ran.
- Note any backwards-incompatible change in the pull request description.

## Reporting bugs

Use the bug report issue template. Include the `use-notify` version, Python version, operating system, the channel involved, reproduction steps, expected and actual behavior, and the full traceback. Remove any tokens, webhook URLs, or other credentials before posting.
