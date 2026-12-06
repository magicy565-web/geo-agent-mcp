from geo_agent.core.skills import get_skill, list_skills


def test_catalog_supports_skill_metadata_and_existing_markdown_skills(tmp_path, monkeypatch):
    from geo_agent.core import skills

    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path)
    modern = tmp_path / "modern"
    modern.mkdir()
    (modern / "SKILL.md").write_text(
        "---\nname: modern\ndescription: >-\n  Audit a page\n  from a saved copy.\n---\n\n# Page audit\n",
        encoding="utf-8",
    )
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "SKILL.md").write_text("# Existing skill\n", encoding="utf-8")
    descriptions = {skill["id"]: skill["description"] for skill in list_skills()}
    assert descriptions == {"modern": "Audit a page from a saved copy.", "legacy": "Existing skill"}


def test_skills_are_discoverable():
    skills = list_skills()
    assert {item["id"] for item in skills} >= {
        "geo-fundamentals", "geo-configuration", "geo-audit", "geo-review"
    }


def test_skill_content_is_available():
    content = get_skill("geo-fundamentals")
    assert content is not None
    assert "cannot guarantee" in content
