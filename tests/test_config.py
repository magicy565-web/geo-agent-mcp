from geo_agent.core.config_service import validate_config
from geo_agent.core.schemas import SiteConfig


def test_config_warns_when_buyer_context_missing():
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example Manufacturing",
    )
    result = validate_config(config)
    assert result.valid
    assert any("products" in warning.lower() for warning in result.warnings)


def test_config_rejects_empty_allowed_actions():
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example Manufacturing",
        allowed_actions=[],
    )
    result = validate_config(config)
    assert not result.valid


def test_audit_permission_is_opt_in_by_default():
    config = SiteConfig(
        site_url="https://example.com",
        organization_name="Example Manufacturing",
    )
    assert config.allowed_actions == ["read"]
