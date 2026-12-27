# Contributing

The default branch is the production release branch. Make changes in a
feature or fix branch and merge through a pull request.

1. Synchronize the default branch: `git switch main`, then `git pull --ff-only origin main`.
2. Create a descriptive branch: `git switch -c fix/short-description`.
3. Keep each commit focused; do not commit credentials, databases, local
   reports containing private information or generated build artifacts.
4. Run the relevant checks before pushing.
5. Open a pull request to main. Review its diff and wait for relevant
   CI checks to pass. Resolve review conversations before merging.
6. Use a merge commit to retain individual commits when that history
   matters, or squash related changes when one commit is preferable.

## Local checks

- Backend (inside backend): `python -m unittest discover -p "test_*.py" -v`.
- Frontend (inside frontend): `npm ci`, `npm run lint`,
  `npx --no-install next typegen`, then
  `npx --no-install tsc --noEmit --incremental false`.
- Linux release scripts (from repository root):
  `python3 -m unittest discover -s tests -p "test_release_scripts.py" -v`.

The backend, frontend and release-script workflows run for all pull
requests to main. The container smoke workflow is path-filtered and
can be run manually when needed. Do not make a path-filtered workflow
a required check unless its skipped cases are handled.

Before merging dependency updates, inspect the changes and verify all
relevant checks. Avoid automatically merging failing or unreviewed
Dependabot pull requests. For security reports, see [SECURITY.md](SECURITY.md).
For release operations, see [the deployment checklist](docs/DEPLOYMENT_CHECKLIST.md)
and [release automation](docs/RELEASE_AUTOMATION.md).

This repository uses production safeguards but passing CI alone does
not establish a successful public deployment.
