from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.catalog.enums import (
    AccreditationStatus,
    AuthorityType,
    CampusType,
    CoverageStatus,
    DomainType,
    DomainVerificationStatus,
    InstitutionStatus,
    InstitutionType,
    OwnershipType,
    ReviewStatus,
    VerificationStatus,
)
from app.database import Base
from app.universities.models import StringArray


def _uuid_str() -> str:
    return str(uuid.uuid4())


class Country(Base):
    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    official_name: Mapped[str] = mapped_column(String(150), nullable=False)
    alpha2: Mapped[str] = mapped_column(String(2), unique=True, nullable=False, index=True)
    alpha3: Mapped[str] = mapped_column(String(3), unique=True, nullable=False, index=True)
    numeric_code: Mapped[str] = mapped_column(String(3), unique=True, nullable=False)
    region: Mapped[str] = mapped_column(String(50), nullable=False, default="Africa")
    subregion: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    coverage_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=CoverageStatus.not_started.value, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    institutions: Mapped[list[Institution]] = relationship("Institution", back_populates="country")
    authorities: Mapped[list[RegulatoryAuthority]] = relationship(
        "RegulatoryAuthority", back_populates="country"
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    publisher: Mapped[str] = mapped_column(String(255), nullable=False)
    accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    license: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )


class RegulatoryAuthority(Base):
    __tablename__ = "regulatory_authorities"
    __table_args__ = (
        UniqueConstraint("country_id", "name", name="uq_regulatory_authorities_country_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    country_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("countries.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    abbreviation: Mapped[str | None] = mapped_column(String(40), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    authority_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default=AuthorityType.national_council.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    country: Mapped[Country] = relationship("Country", back_populates="authorities")
    accreditation_records: Mapped[list[AccreditationRecord]] = relationship(
        "AccreditationRecord", back_populates="authority"
    )


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    aua_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    legacy_university_id: Mapped[int | None] = mapped_column(
        Integer, unique=True, nullable=True, index=True
    )
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    official_name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_normalized: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    abbreviation: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    country_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("countries.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    institution_type: Mapped[str] = mapped_column(
        String(60), nullable=False, default=InstitutionType.university.value, index=True
    )
    ownership: Mapped[str] = mapped_column(
        String(30), nullable=False, default=OwnershipType.unknown.value, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    established_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=InstitutionStatus.active.value, index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=VerificationStatus.unverified.value, index=True
    )
    evidence_level: Mapped[str | None] = mapped_column(String(40), nullable=True)
    primary_website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    alternative_names: Mapped[list[str]] = mapped_column(StringArray, default=list, nullable=False)
    former_names: Mapped[list[str]] = mapped_column(StringArray, default=list, nullable=False)
    official_languages: Mapped[list[str]] = mapped_column(StringArray, default=list, nullable=False)
    emails: Mapped[list[str]] = mapped_column(StringArray, default=list, nullable=False)
    postal_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    social_urls: Mapped[list[str]] = mapped_column(StringArray, default=list, nullable=False)
    parent_institution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_source_access_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    country: Mapped[Country] = relationship("Country", back_populates="institutions")
    campuses: Mapped[list[Campus]] = relationship(
        "Campus", back_populates="institution", cascade="all, delete-orphan"
    )
    domains: Mapped[list[Domain]] = relationship(
        "Domain", back_populates="institution", cascade="all, delete-orphan"
    )
    accreditation_records: Mapped[list[AccreditationRecord]] = relationship(
        "AccreditationRecord", back_populates="institution", cascade="all, delete-orphan"
    )
    source_links: Mapped[list[InstitutionSource]] = relationship(
        "InstitutionSource", back_populates="institution", cascade="all, delete-orphan"
    )
    identifiers: Mapped[list[InstitutionIdentifier]] = relationship(
        "InstitutionIdentifier", back_populates="institution", cascade="all, delete-orphan"
    )


class Campus(Base):
    __tablename__ = "campuses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    campus_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default=CampusType.main.value
    )
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    city_normalized: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    region: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    is_main_campus: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=InstitutionStatus.active.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    institution: Mapped[Institution] = relationship("Institution", back_populates="campuses")


class Domain(Base):
    __tablename__ = "domains"
    __table_args__ = (
        UniqueConstraint("institution_id", "domain", name="uq_domains_institution_domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    domain: Mapped[str] = mapped_column(String(253), nullable=False, index=True)
    domain_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default=DomainType.primary.value
    )
    verification_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=DomainVerificationStatus.unverified.value, index=True
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    institution: Mapped[Institution] = relationship("Institution", back_populates="domains")
    source: Mapped[Source | None] = relationship("Source")


class AccreditationRecord(Base):
    __tablename__ = "accreditation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    authority_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("regulatory_authorities.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default=AccreditationStatus.not_verified.value, index=True
    )
    accreditation_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), nullable=True
    )

    institution: Mapped[Institution] = relationship(
        "Institution", back_populates="accreditation_records"
    )
    authority: Mapped[RegulatoryAuthority | None] = relationship(
        "RegulatoryAuthority", back_populates="accreditation_records"
    )
    source: Mapped[Source | None] = relationship("Source")


class InstitutionSource(Base):
    __tablename__ = "institution_sources"

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), primary_key=True
    )
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    claim_scope: Mapped[str] = mapped_column(String(80), nullable=False, default="general")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    institution: Mapped[Institution] = relationship("Institution", back_populates="source_links")
    source: Mapped[Source] = relationship("Source")


class InstitutionIdentifier(Base):
    __tablename__ = "institution_identifiers"
    __table_args__ = (
        UniqueConstraint(
            "scheme", "identifier_value", name="uq_institution_identifiers_scheme_value"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scheme: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    identifier_value: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    institution: Mapped[Institution] = relationship("Institution", back_populates="identifiers")
    source: Mapped[Source | None] = relationship("Source")


class InstitutionMerger(Base):
    __tablename__ = "institution_mergers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    source_institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ChangeLog(Base):
    __tablename__ = "change_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    institution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    field_name: Mapped[str] = mapped_column(String(80), nullable=False)
    previous_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    source_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sources.id", ondelete="SET NULL"), nullable=True
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False, default="system")
    review_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=ReviewStatus.approved.value
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
