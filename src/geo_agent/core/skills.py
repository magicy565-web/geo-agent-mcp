from __future__ import annotations

from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[3] / "skills"


def list_skills() -> list[dict[str, str]]:
    result = []
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        result.append({
            "id": path.parent.name,
            "title": path.parent.name.replace("-", " ").title(),
            "description": path.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip(),
        })
    return result


def get_skill(skill_id: str) -> str | None:
    if not skill_id.replace("-", "").isalnum():
        return None
    path = (SKILLS_DIR / skill_id / "SKILL.md").resolve()
    if SKILLS_DIR.resolve() not in path.parents or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
