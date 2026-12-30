# Verify a published Maple Library demo

Run the verifier from the deployed checkout using Python 3.11 or newer.
Replace both example hosts with your own lowercase HTTPS origins. Seed only
the built-in two-page Maple Library sample. Other inventories fail by design.

~~~sh
mkdir -p verification-reports
python3 scripts/verify_demo.py --frontend https://demo.example.org \
  --api https://api.example.org --revision "$(git rev-parse HEAD)" \
  --report "verification-reports/$(date -u +%Y%m%dT%H%M%SZ).json"
~~~

| Mode | Requests | Expected evidence |
| --- | --- | --- |
| Default | Five GETs | App HTML, health, exact CORS origin, read-only flag, inventory and totals |
| --mode search | Adds one search | The sample borrowing policy on page 1 |
| --mode answer | Adds one search and one AI request to default | Eight books, 21 days and a matching page citation |

Answer mode consumes shared provider quota. There are no automatic retries.
A socket timeout defaults to 30 seconds. Use --timeout 90 for cold starts.

Exit 0 means all requested checks passed. Exit 1 means a check failed.
Exit 2 means invalid arguments or a receipt could not be created. Existing
receipts are never overwritten. The revision is supplied by the operator.
Check the deployment log to confirm the running revision.

Review the actual source and answer for contradictions. Independently verify
browser preflight, mutation restrictions, unsupported questions, backup recovery
and restarts using the [deployment checklist](DEPLOYMENT_CHECKLIST.md).
