from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from geo_agent.core.models import OrganizationConfig
from geo_agent.core.schemas import SiteConfig, ValidationResult


def validate_config(config: SiteConfig) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []
    if not config.brand_names:
        warnings.append("No brand aliases configured; brand-mention monitoring may be incomplete.")
    if not config.products:
        warnings.append("No products configured; buyer-intent coverage cannot be assessed.")
    if not config.target_markets:
        warnings.append("No target markets configured.")
    if not config.buyer_profiles:
        warnings.append("No buyer profiles configured.")
    if not config.allowed_actions:
        errors.append("At least one allowed action must be configured.")
    return ValidationResult(valid=not errors, errors=errors, warnings=warnings)


def get_config(db: Session, organization_id: str, site_id: str) -> tuple[SiteConfig | None, int]:
    row = db.scalar(select(OrganizationConfig).where(
        OrganizationConfig.organization_id == organization_id,
        OrganizationConfig.site_id == site_id,
    ))
    if row is None:
        return None, 0
    return SiteConfig.model_validate_json(row.config_json), row.version


def save_config(db: Session, organization_id: str, config: SiteConfig) -> int:
    validation = validate_config(config)
    if not validation.valid:
        raise ValueError("; ".join(validation.errors))
    row = db.scalar(select(OrganizationConfig).where(
        OrganizationConfig.organization_id == organization_id,
        OrganizationConfig.site_id == config.site_id,
    ))
    if row is None:
        row = OrganizationConfig(
            organization_id=organization_id,
            site_id=config.site_id,
            version=1,
            config_json=config.model_dump_json(),
        )
        db.add(row)
    else:
        row.version += 1
        row.config_json = config.model_dump_json()
    db.commit()
    return row.version
