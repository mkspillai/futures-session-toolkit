# Security policy

This project is early-stage open-source software. Security fixes are developed
for the current main branch and latest published release where practical.
Older releases are not independently maintained.

## Reporting a vulnerability

Please use the repository's [Security advisories](https://github.com/mkspillai/futures-session-toolkit/security/advisories)
page and select **Report a vulnerability** if private reporting is available.
If not, open a public issue requesting a private reporting channel **without**
including exploit details or sensitive information. Do not post a vulnerability
reproducer publicly before maintainers have had an opportunity to investigate.

Include the affected version, impact, reproduction steps using synthetic data,
and any proposed fix in the private report. Never include account credentials,
API tokens, personal trade records, or proprietary market data.

## Security and privacy boundaries

- Open Trading Diary is a standalone, local-first application. Its intended
  operation requires no network requests for trading data; the build restricts
  script execution to known SHA-256 hashes and blocks network connections.
- Local browser storage and downloaded backups are not encrypted by the app.
  Shared browser profiles, browser extensions, device compromise, or backups
  can expose data. Keep your own backups and protect your device.
- The diary does not connect to brokers or place orders. Its analytics and
  drawdown estimates are not verified against every broker or prop firm.
- GitHub Actions use full commit SHA pins for direct workflow actions.
  Review upstream changes before updating those pins. This is not an
  independent security audit or a guarantee against dependency compromise.
