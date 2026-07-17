# Security policy

AccessFlow is a portfolio demonstration and is not intended to manage real production identities.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Contact the repository owner privately with:

- affected component and endpoint
- reproduction steps
- expected versus observed behavior
- suggested remediation, when available

## Demo limitations

The project intentionally uses header-based actor simulation and mock integrations. A production deployment should add OIDC authentication, signed tokens, secret management, database migrations, rate limiting, centralized monitoring, and a formal threat model.
