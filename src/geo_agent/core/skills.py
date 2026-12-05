from __future__ import annotations

from geo_agent.core.config import resource_dir

SKILLS_DIR = resource_dir("GEO_SKILLS_DIR", "skills")


def list_skills() -> list[dict[str, str]]:
    result = []
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        result.append({
            "id": path.parent.name,
            "title": path.parent.name.replace("-", " ").title(),
            "description": lines[0].lstrip("# ").strip() if lines else path.parent.name,
        })
    return result


def get_skill(skill_id: str) -> str | None:
    if not skill_id or not skill_id.replace("-", "").isalnum():
        return None
    path = (SKILLS_DIR / skill_id / "SKILL.md").resolve()
    if SKILLS_DIR.resolve() not in path.parents or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
