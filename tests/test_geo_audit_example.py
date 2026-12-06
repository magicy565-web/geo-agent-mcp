import json
import re

from geo_agent.core.skills import SKILLS_DIR


def test_offline_audit_handoff_resolves_against_the_distributed_skill():
    skill = SKILLS_DIR / "geo-audit"
    instructions = (skill / "SKILL.md").read_text(encoding="utf-8")
    references = set(re.findall(r"\]\((references/[^)]+)\)", instructions))
    assert {"references/product-page.md", "references/audit.json", "references/review.md"} <= references
    for reference in references:
        assert (skill / reference).is_file(), reference

    examples = skill / "references"
    draft = json.loads((examples / "audit.json").read_text(encoding="utf-8"))
    source = (examples / draft["source"]).read_text(encoding="utf-8")
    passages = {}
    section = None
    for line in source.splitlines():
        if line.startswith("## "):
            section = line.removeprefix("## ")
            passages[section] = []
        elif line.startswith("> ") and section is not None:
            passages[section].append(line.removeprefix("> "))

    evidence_ids = set()
    for entry in draft["evidence"]:
        assert entry["id"] not in evidence_ids
        evidence_ids.add(entry["id"])
        assert entry["quote"] and entry["quote"] in "\n".join(passages[entry["section"]])
    assert evidence_ids
    assert draft["recommendations"]
    for recommendation in draft["recommendations"]:
        assert recommendation["evidence"] and set(recommendation["evidence"]) <= evidence_ids
        assert recommendation["action"].strip() and recommendation["acceptance_criteria"].strip()
