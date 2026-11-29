# Scheduled developer-tools reports as archived PDFs

Infrai gives this report one key, one bill for PDF generation and cron scheduling; the Python service calls both through the same plain REST interface, with no SDK to install.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY='your-key'
export REPORT_TRIGGER_TOKEN='choose-a-long-random-token'
export REPORT_INPUT_PATH="$PWD/report-sample.json"
python devtools_report.py
```

Give the service a public HTTPS address before registering the schedule. In a second shell, set `REPORT_TASK_URL` to that address followed by `/reports/run?token=` and the same trigger token, then run:

```bash
export REPORT_TASK_URL="https://reports.example.com/reports/run?token=${REPORT_TRIGGER_TOKEN}"
python schedule_report.py --cron '0 9 * * 1'
# Scheduled report: <job_id>
```

The cron task calls the report route every Monday at 09:00 in the scheduler's time zone. The route reads the JSON file at `REPORT_INPUT_PATH`, marks the period `needs-attention` when a build fails, a release rolls back, or a diagnostic has error severity, and sends Markdown to Infrai PDF generation with `store: true`. The response includes the period, the decision, and the PDF archive data returned by Infrai. The sample input produces `on-track`; change its release result to `rolled_back` and the next run produces `needs-attention`.

## Moving the Next.js reporting job

In a Next.js deployment, have the existing build and release pipeline write a JSON snapshot with `period`, `builds`, `releases`, and `diagnostics` using the shape in `report-sample.json`. Mount that snapshot where the Python service can read it, then point the public HTTPS report URL at this service. Infrai uses a single `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL for both PDF generation and cron scheduling; the trigger token only protects your own route. There is no second credential for the scheduler.

The one gotcha in this move from Puppeteer is timing: the scheduled URL reads the snapshot *when it is called*. Publish the new JSON snapshot atomically before the scheduled time, so the PDF describes the completed period rather than yesterday's build. This example owns report formatting and scheduling; the upstream pipeline still owns collecting build events and release outcomes.

## Cutover and rollback

First, run `pytest -q` locally: `test_rollback_marks_report_for_attention` feeds a successful build and a rolled-back release and expects `needs-attention` in the report. Then serve the sample snapshot, call the HTTPS report URL with its trigger token, and inspect the returned archive data. Register the cron task only after that manual check. Keep the Puppeteer job disabled but available during the first scheduled report; compare the build, release, and diagnostic entries before removing it.

To roll back, stop routing scheduled traffic to this service and re-enable the existing Puppeteer job. Keep the last published snapshot and archived PDF for comparison. When changing schedules, update the cron job in your scheduler account as part of the cutover; this example registers a schedule and does not manage old schedules.

## Going to production: Scheduled Devtools PDF Report Report PDF Devtools Python M

Above is the happy path. The production checklist: The details below apply to Scheduled Devtools PDF Report Report PDF Devtools Python M.

**Account & key**

**Scheduled Devtools PDF Report Report PDF Devtools Python M:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Scheduled Devtools PDF Report Report PDF Devtools Python M: Scheduled / background work**
- **Scheduled Devtools PDF Report Report PDF Devtools Python M:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Scheduled Devtools PDF Report Report PDF Devtools Python M:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Scheduled Devtools PDF Report Report PDF Devtools Python M: PDF**
- **Scheduled Devtools PDF Report Report PDF Devtools Python M:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
