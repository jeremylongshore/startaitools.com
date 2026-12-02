"""Store only structured envelope evidence emitted by the canonical packet mail sender."""

import argparse
import fcntl
import json
import os
import re
import sys
from datetime import UTC, datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("exit_code", type=int)
    parser.add_argument("classification")
    parser.add_argument("slug", nargs="*")
    args = parser.parse_args()
    os.umask(0o077)
    observed_at = datetime.now(UTC)
    receipt = {
        "observed_at": observed_at.isoformat(),
        "exit_code": args.exit_code,
        "classification": args.classification,
        "slugs": args.slug,
        "message_id": None,
        "sent_copy": "unknown",
    }
    # Absent fields are unknown. The canonical sender may exit before receiving
    # any envelope response, and its partial-success path can omit Message-ID.
    for line in sys.stdin:
        value = line.strip()
        field = re.fullmatch(r"(accepted|rejected|pending):\s*(.*)", value, re.I)
        if field:
            key, addresses = field.groups()
            items = [x.strip() for x in addresses.split(",") if x.strip() != "(none)"]
            if all(re.fullmatch(r"[^\s@,<>]+@[^\s@,<>]+", x) for x in items):
                receipt[key.lower()] = items
        message = re.fullmatch(r"Message ID:\s*(<[^<>\s]+@[^<>\s]+>)", value)
        if message:
            receipt["message_id"] = message[1]
        if "Copy filed to Sent folder" in value:
            receipt["sent_copy"] = "filed"
        elif "Sent-folder copy failed" in value:
            receipt["sent_copy"] = "failed"

    args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    args.directory.chmod(0o700)
    path = args.directory / f"smtp-{observed_at:%Y-%m}.jsonl"
    with open(path, "a", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        os.fchmod(handle.fileno(), 0o600)
        handle.write(json.dumps(receipt, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


if __name__ == "__main__":
    main()
