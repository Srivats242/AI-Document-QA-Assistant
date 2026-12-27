# Security policy

The AI Document Q&A Assistant is a portfolio application. The intended
public deployment is a read-only demo using approved sample documents,
not a service for confidential or regulated information.

## Supported code

Security fixes are intended for the current `main` branch. Older
commits and experimental configurations are not maintained as separate
supported releases.

## Reporting a vulnerability

Please report security issues privately using the repository's Security
tab and the private vulnerability reporting option, if enabled. Describe
the affected version, endpoint or feature, the impact, and minimal
reproduction steps using fictional or otherwise approved data.

If private reporting is unavailable, open a GitHub issue requesting a
private contact method without including the vulnerability details.
Do not post exploit code, credentials, private documents, personal data
or sensitive logs in public issues or pull requests. Do not test against
a shared demo in ways that disrupt service, expose other users' data or
consume the shared quota. Use an isolated local instance for testing.

Reports will be reviewed as maintainer availability permits; no fixed
response-time or remediation guarantee is implied. Please allow the
maintainer an opportunity to investigate and address the issue before
public disclosure.

## Deployment and data handling

- Keep the Groq key server-side and never commit real environment files.
- Treat indexed passages and filenames in the public demo as public.
- Use the production read-only mode, separate storage, request budgets
  and exact HTTPS frontend origin. CORS is not authentication.
- Keep the API and frontend behind HTTPS ingress, with administrative
  access restricted.
- Review dependency updates and run tests before deploying.
- If a credential is exposed, revoke or rotate it promptly; removing it
  from the latest Git commit alone does not invalidate it.

See [production readiness](docs/PRODUCTION_READINESS.md) for implemented
safeguards and remaining deployment responsibilities.
