"""Check a single-page GEO review and count evidenced answers in a fixed buyer panel."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

STATUSES = ("complete", "partial", "missing", "conflict")


def required_string(record, field):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected a nonempty {field} in {record.get('id', 'record')}")
    return value


def coverage(panel, page, review):
    if not isinstance(panel, list) or not panel or not isinstance(review, dict):
        raise ValueError("Supply a nonempty question panel and a review object")
    if hashlib.sha256(page).hexdigest() != review.get("page_sha256"):
        raise ValueError("The review belongs to a different page revision")
    html = page.decode("utf-8")
    pending = set()
    for item in panel:
        if not isinstance(item, dict):
            raise TypeError("Invalid question")
        qid = required_string(item, "id")
        required_string(item, "question")
        if qid in pending:
            raise ValueError(f"Repeated panel question {qid}")
        pending.add(qid)

    answers = review.get("answers")
    if not isinstance(answers, list):
        raise TypeError("Supply an answers list")
    counts = Counter()
    for answer in answers:
        if not isinstance(answer, dict):
            raise TypeError("Invalid answer")
        qid = required_string(answer, "id")
        if qid not in pending:
            raise ValueError(f"Unexpected or repeated answer {qid}")
        pending.remove(qid)
        status = required_string(answer, "status")
        if status not in STATUSES:
            raise ValueError(f"Unknown status for {qid}: {status}")
        required_string(answer, "answer")
        required_string(answer, "location")
        required_string(answer, "basis")
        if required_string(answer, "quote") not in html:
            raise ValueError(f"Cannot locate the candidate quote for {qid}")
        if status != "complete":
            for field in ("owner", "action", "acceptance"):
                required_string(answer, field)
        counts[status] += 1
    if pending:
        raise ValueError(f"Missing answers: {', '.join(sorted(pending))}")
    result = {"total": len(panel), **{status: counts[status] for status in STATUSES}}
    if "coverage" in review and review["coverage"] != result:
        raise ValueError("Reported coverage differs from the individual answers")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "candidate", "review"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = coverage(
            json.loads(args.panel.read_text(encoding="utf-8")),
            args.candidate.read_bytes(),
            json.loads(args.review.read_text(encoding="utf-8")),
        )
    except (ValueError, TypeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
