from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class SiteConfig(BaseModel):
    site_id: str = Field(default="default", min_length=1, max_length=255)
    site_url: HttpUrl
    organization_name: str = Field(min_length=1, max_length=200)
    brand_names: list[str] = Field(default_factory=list, max_length=30)
    target_markets: list[str] = Field(default_factory=list, max_length=30)
    target_languages: list[str] = Field(default_factory=lambda: ["en"], max_length=20)
    products: list[str] = Field(default_factory=list, max_length=100)
    buyer_profiles: list[str] = Field(default_factory=list, max_length=50)
    allowed_actions: list[str] = Field(default_factory=lambda: ["read", "audit"], max_length=20)
    notes: str = Field(default="", max_length=5000)


class ConfigEnvelope(BaseModel):
    config: SiteConfig


class ValidationResult(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
