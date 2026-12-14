"""Verify the selected Lark user session and let the CLI refresh it when due."""

import datetime as dt
import json
import sys

from archive_worklog import auth_status_payload, run_lark


def renew() -> int:
    verified, _ = auth_status_payload()
    if not verified:
        return 1
    user = verified.get("identities", {}).get("user", {})
    if user.get("tokenStatus") in {"expired", "no_token", "missing"}:
        return 2
    if user.get("verified") is not True:
        return 1

    status = run_lark(["auth", "status", "--json"], check=False)
    if status.returncode:
        return 1
    try:
        current = json.loads(status.stdout)["identities"]["user"]
        if not user.get("openId") or current.get("openId") != user["openId"]:
            return 1
        if current.get("tokenStatus") != "valid":
            return 1
        if not current.get("refreshExpiresAt"):
            return 2
        deadline = dt.datetime.fromisoformat(current["refreshExpiresAt"].replace("Z", "+00:00"))
        return 0 if deadline > dt.datetime.now(dt.timezone.utc) else 2
    except (KeyError, TypeError, ValueError):
        return 1


if __name__ == "__main__":
    sys.exit(renew())
