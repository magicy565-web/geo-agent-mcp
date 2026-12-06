import hashlib
import importlib.util
import json
from copy import deepcopy
from pathlib import Path

import pytest

from geo_agent.core.skills import SKILLS_DIR

ROOT = SKILLS_DIR / "geo-audit"
CASES = Path(__file__).parent / "fixtures" / "ka-travel-rods"
spec = importlib.util.spec_from_file_location("buyer_coverage", ROOT / "scripts" / "buyer_coverage.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.fixture
def sample():
    page = (CASES / "candidate.html").read_bytes()
    panel = json.loads((CASES / "panel.json").read_text(encoding="utf-8"))
    assert len(panel) == 6
    # Exercise the mechanical checks independently of the semantic review.
    subset = [panel[0], panel[2]]
    review = {
        "page_sha256": hashlib.sha256(page).hexdigest(),
        "answers": [
            {"id": subset[0]["id"], "status": "partial", "location": "LEGEND / travel",
             "quote": "Rod packed length: 63 cm.", "basis": "L1; no case data",
             "answer": "The rod packs to 63 cm. I would check its case against airline limits.",
             "owner": "supplier", "action": "Confirm the case exterior dimensions.",
             "acceptance": "Either cite measured case dimensions or keep cabin fit conditional."},
            {"id": subset[1]["id"], "status": "missing", "location": "NAUTIC",
             "quote": "Offshore light popping", "basis": "N1 describes popping.",
             "answer": "The page does not document a medium jigging rating.",
             "owner": "product", "action": "Ask whether the rod is rated for medium jigging.",
             "acceptance": "State a jig rating only with supplier confirmation."},
        ],
    }
    return subset, page, review


def test_counts_open_questions_in_the_denominator(sample):
    assert checker.coverage(*sample) == {
        "total": 2, "complete": 0, "partial": 1, "missing": 1, "conflict": 0,
    }


def test_rejects_an_inflated_reported_total(sample):
    panel, page, review = sample
    review["coverage"] = {"total": 2, "complete": 2}
    with pytest.raises(ValueError, match="individual answers"):
        checker.coverage(panel, page, review)


@pytest.mark.parametrize("change", ["omitted", "repeated", "misquoted", "unknown", "no_answer", "no_action"])
def test_rejects_incomplete_or_untraceable_handoffs(sample, change):
    panel, page, review = sample
    answers = review["answers"]
    if change == "omitted":
        answers.pop()
    elif change == "repeated":
        answers.append(deepcopy(answers[0]))
    elif change == "misquoted":
        answers[0]["quote"] = "Rod packed length: 63 mm."
    elif change == "unknown":
        answers[0]["status"] = "likely"
    elif change == "no_answer":
        answers[0].pop("answer")
    else:
        answers[1].pop("acceptance")
    with pytest.raises(ValueError):
        checker.coverage(panel, page, review)


@pytest.mark.parametrize("replacement", [b"", b"Rod packed length: 63 mm."])
def test_revised_candidate_requires_fresh_evidence(sample, replacement):
    panel, page, review = sample
    revised = page.replace(b"Rod packed length: 63 cm.", replacement)
    with pytest.raises(ValueError, match="different page revision"):
        checker.coverage(panel, revised, review)
    review["page_sha256"] = hashlib.sha256(revised).hexdigest()
    with pytest.raises(ValueError, match="Cannot locate"):
        checker.coverage(panel, revised, review)
