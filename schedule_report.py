"""Register the report URL as a recurring task."""

import argparse
import hashlib
import os
from urllib.parse import parse_qsl, urlsplit

from devtools_report import InfraiError, infrai_post


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cron", required=True, help="Cron expression, quoted in the shell")
    args = parser.parse_args()
    task = os.environ["REPORT_TASK_URL"]
    url = urlsplit(task)
    if url.scheme != "https" or not url.netloc or not any(
        name == "token" and value for name, value in parse_qsl(url.query)
    ):
        parser.error("REPORT_TASK_URL must be an HTTPS report URL with a token query parameter")
    try:
        request_id = "schedule-" + hashlib.sha256(f"{args.cron}:{task}".encode()).hexdigest()
        result = infrai_post("/v1/cron/create", {"cron_expr": args.cron, "task": task}, request_id)
    except InfraiError as exc:
        parser.exit(1, f"Schedule request rejected: {exc.code}\n")
    print(f"Scheduled report: {result['job_id']}")


if __name__ == "__main__":
    main()
