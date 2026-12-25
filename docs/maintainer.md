# Maintainer and release guide

## Development

Use Python 3.10 or newer. Run the full unit test suite before each release.
```sh
python -m pip install .
python -m unittest discover -s tests -v
python -m pip install build twine
python -m build
python -m twine check dist/*
```

Python 3.10–3.13 are tested by the GitHub Actions matrix. Market data
must be synthetic or appropriately licensed and permitted for redistribution.

## Publish to PyPI with Trusted Publishing

The project uses an OIDC Trusted Publisher rather than a long-lived API token.
A maintainer must first configure the pending publisher on PyPI with the
project name `futures-session-toolkit`, GitHub owner `mkspillai`, repository
`futures-session-toolkit`, workflow filename `publish.yml`, and environment
`pypi`. See the [official PyPI guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

A configured pending publisher does not reserve a package name until the first
successful upload. Verify name availability and publisher ownership before release.

Publication is an explicit action: run the `Publish to PyPI` workflow on the
main branch, or commit a new version string to `.release/publish.txt` after
updating package metadata, tests and changelog. Do not change this marker
until authorization is in place and the release is ready. The workflow checks
the marker matches package metadata on push, tests the distribution, builds
wheel and source archive, checks metadata and then uses OIDC to publish.
Never paste API tokens in issues, files, commit messages or chats.

## Community evidence

The project is young. Use honest, timestamped GitHub and PyPI observations
to track progress; do not count the maintainer's own synthetic tests as
external adoption.

Useful metrics:
- Independently authored merged pull requests (count unique external authors
  in a rolling 12-month period, excluding bots and the maintainer).
- External issue reports and reproducible user feedback.
- Stars and forks (interest indicators, not necessarily active users).
- Package downloads where verifiable analytics are available (downloads are
  not necessarily unique users).
- Examples or downstream projects independently referencing the toolkit.

Record the date, measurement period, source URL, and method for each figure.
Do not buy or exchange stars, downloads, or contributions, fabricate users,
or submit promotional messages to unrelated projects. Focus on solving real
problems, useful documentation, and responsive maintenance.
