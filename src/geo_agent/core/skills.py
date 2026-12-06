from __future__ import annotations

import yaml

from geo_agent.core.config import resource_dir

SKILLS_DIR = resource_dir("GEO_SKILLS_DIR", "skills")


def _catalog_description(content: str, default: str) -> str:
    first, _, body = content.partition("\n")
    if first.strip() == "---":
        lines = body.splitlines()
        if "---" in lines:
            end = lines.index("---")
            try:
                metadata = yaml.safe_load("\n".join(lines[:end]))
            except yaml.YAMLError:
                metadata = None
            description = metadata.get("description") if isinstance(metadata, dict) else None
            if isinstance(description, str) and description.strip():
                return description.strip()
            body = "\n".join(lines[end + 1:])
        first = next((line for line in body.splitlines() if line.startswith("# ")), "")
    return first.lstrip("# ").strip() or default


def list_skills() -> list[dict[str, str]]:
    result = []
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        content = path.read_text(encoding="utf-8")
        result.append({
            "id": path.parent.name,
            "title": path.parent.name.replace("-", " ").title(),
            "description": _catalog_description(content, path.parent.name),
        })
    return result


def get_skill(skill_id: str) -> str | None:
    if not skill_id or not skill_id.replace("-", "").isalnum():
        return None
    path = (SKILLS_DIR / skill_id / "SKILL.md").resolve()
    if SKILLS_DIR.resolve() not in path.parents or not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
