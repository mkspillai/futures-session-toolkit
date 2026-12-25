# Contributing

Thanks for considering a contribution. The goal is a small, auditable toolkit,
not a black-box signal service.

1. Open an issue describing the use case or reproducible problem.
2. Fork the repository and create a focused change.
3. Add tests covering the behavior, including invalid inputs and relevant boundaries.
4. Run `python -m pip install .` and `python -m unittest discover -s tests -v`.
5. Write a clear pull request describing behavior changes and limitations.

Prefer the Python standard library where practical; discuss new dependencies first.
Do not add private or licensed market data, real account credentials, personal information,
or third-party code without permission and appropriate attribution. Synthetic fixtures
should be clearly identified. No promotional performance claims or fabricated metrics.

Please be respectful, constructive, and specific. Harassment and discrimination are not
welcome. Maintainers may close off-topic or abusive issues and pull requests.

Report security vulnerabilities privately where possible; see [SECURITY.md](SECURITY.md).
