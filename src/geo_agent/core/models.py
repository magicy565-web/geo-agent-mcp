from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from geo_agent.core.database import Base


class OrganizationConfig(Base):
    __tablename__ = "organization_configs"
    __table_args__ = (UniqueConstraint("organization_id", "site_id", name="uq_org_site"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(120), index=True)
    site_id: Mapped[str] = mapped_column(String(255), default="default")
    version: Mapped[int] = mapped_column(Integer, default=1)
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
