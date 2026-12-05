from geo_agent.core.skills import get_skill, list_skills


def test_skills_are_discoverable():
    skills = list_skills()
    assert {item["id"] for item in skills} >= {
        "geo-fundamentals", "geo-configuration", "geo-audit", "geo-review"
    }


def test_skill_content_is_available():
    content = get_skill("geo-fundamentals")
    assert content is not None
    assert "cannot guarantee" in content
