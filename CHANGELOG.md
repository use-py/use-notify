# Changelog

## 0.5.0 - 2026-12-10

### Added

- Add a shared `HttpChannel` base for the HTTP-based channels (Bark, Chanify,
  DingTalk, Feishu, Ntfy, PushDeer, Pushover, WeChat), replacing the duplicated
  sync/async send logic in each channel. Unsupported request methods and payload
  kinds now raise `ValueError` instead of failing obscurely.
- Add MIT `LICENSE`, `SECURITY.md`, issue and pull request templates,
  `CONTRIBUTING.md` and `dependabot.yml` to the repository.

### Changed

- **Breaking:** raise the minimum supported Python from 3.8 to 3.11
  (`requires-python = ">=3.11,<4.0"`); CI now tests 3.11 and 3.12 only.
- Bump dependencies: anyio 4.12.1 → 4.16.0, certifi 2026.2.25 → 2026.10.18,
  idna 3.11 → 3.15, and dev tooling (pytest 9.0.3, pytest-asyncio 1.5.0,
  black 26.10.1, pylint 4.0.9, virtualenv 21.14.13, filelock 4.4.2).
- Published metadata now declares `Requires-Python: >=3.11,<4.0` and
  `License: MIT`; previous releases still advertise Python 3.8 and no license.

### Tests

- Cover the shared HTTP transport, including rejection of unsupported methods
  and payload kinds. The suite now runs 129 tests.

## 0.4.0 - 2026-07-11

### Added

- Support dynamic channel credentials by allowing fields such as `token`, `topic`,
  and `user` to be zero-argument callables resolved when a request is built.
- Add CI coverage enforcement with a 95% minimum total coverage threshold.
- Add explicit channel registry lookup for `Notify.from_settings`.

### Fixed

- Avoid rendering `None` in title-less Chanify and WeChat messages.
- Align Email async missing-recipient logging with the documented `to_emails`
  field.
- Avoid over-redacting ordinary single-segment URLs while still redacting
  secret-like provider paths.
- Reject bool values for numeric retry and Email port configuration.

### Tests

- Expand channel, retry, Email, provider response, redaction, and dynamic
  credential coverage. The suite now runs 126 tests with 97% total coverage.
