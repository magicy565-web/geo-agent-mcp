from __future__ import annotations

from typing import Literal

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
    # Auditing is opt-in; reading public site configuration is the safe default.
    allowed_actions: list[Literal["read", "audit"]] = Field(default_factory=lambda: ["read"], max_length=20)
    notes: str = Field(default="", max_length=5000)


class ConfigEnvelope(BaseModel):
    config: SiteConfig


class ValidationResult(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]


class ReviewSubmission(BaseModel):
    decision: Literal["PASS", "NEEDS_REVISION", "BLOCKED", "REJECTED"]
    feedback: str = Field(default="", max_length=10000)
    evidence: list[str] = Field(default_factory=list, max_length=30)
    reviewer_label: str = Field(default="reviewer", min_length=1, max_length=120)


class AnomalySubmission(BaseModel):
    site_id: str = Field(default="default", min_length=1, max_length=255)
    workflow_run_id: int | None = None
    category: str = Field(min_length=1, max_length=80)
    severity: Literal["info", "warning", "critical"] = "warning"
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(min_length=1, max_length=5000)
    evidence: list[str] = Field(default_factory=list, max_length=30)


class AnomalyReview(BaseModel):
    decision: Literal["confirm", "dismiss", "resolve"]
    note: str = Field(default="", max_length=5000)


class RecommendationSubmission(BaseModel):
    site_id: str = Field(default="default", min_length=1, max_length=255)
    workflow_run_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=240)
    problem: str = Field(min_length=1, max_length=5000)
    action: str = Field(min_length=1, max_length=5000)
    evidence: list[str] = Field(min_length=1, max_length=30)
    acceptance_criteria: str = Field(min_length=1, max_length=3000)
    priority: Literal["low", "medium", "high"] = "medium"
    risk: Literal["low", "medium", "high"] = "low"


class RecommendationDecision(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=5000)


class SiteAuditRequest(BaseModel):
    site_id: str = Field(default="default", min_length=1, max_length=255)
    workflow_run_id: int = Field(gt=0)


class VisibilitySnapshotRequest(BaseModel):
    site_id: str = Field(default="default", min_length=1, max_length=255)
    workflow_run_id: int = Field(gt=0)
    days: int = Field(default=30, ge=1, le=365)
