"""Create canonical continental multi-entity schema.

Revision ID: 0002_create_canonical_schema
Revises: 0001_create_universities
Create Date: 2026-11-29 06:55:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.universities.models import StringArray

revision: str = "0002_create_canonical_schema"
down_revision: str | Sequence[str] | None = "0001_create_universities"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "countries",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("official_name", sa.String(length=150), nullable=False),
        sa.Column("alpha2", sa.String(length=2), nullable=False),
        sa.Column("alpha3", sa.String(length=3), nullable=False),
        sa.Column("numeric_code", sa.String(length=3), nullable=False),
        sa.Column(
            "region", sa.String(length=50), nullable=False, server_default=sa.text("'Africa'")
        ),
        sa.Column("subregion", sa.String(length=50), nullable=False),
        sa.Column(
            "coverage_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'not_started'"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("numeric_code", name="uq_countries_numeric_code"),
    )
    op.create_index("ix_countries_id", "countries", ["id"])
    op.create_index("ix_countries_name", "countries", ["name"], unique=True)
    op.create_index("ix_countries_alpha2", "countries", ["alpha2"], unique=True)
    op.create_index("ix_countries_alpha3", "countries", ["alpha3"], unique=True)
    op.create_index("ix_countries_subregion", "countries", ["subregion"])
    op.create_index("ix_countries_coverage_status", "countries", ["coverage_status"])

    op.create_table(
        "sources",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("publisher", sa.String(length=255), nullable=False),
        sa.Column("accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("license", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_sources_source_type", "sources", ["source_type"])

    op.create_table(
        "regulatory_authorities",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "country_id",
            sa.Integer(),
            sa.ForeignKey("countries.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("abbreviation", sa.String(length=40), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column(
            "authority_type",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'national_council'"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("country_id", "name", name="uq_regulatory_authorities_country_name"),
    )
    op.create_index(
        "ix_regulatory_authorities_country_id", "regulatory_authorities", ["country_id"]
    )

    op.create_table(
        "institutions",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("aua_id", sa.String(length=20), nullable=False),
        sa.Column("legacy_university_id", sa.Integer(), nullable=True),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("official_name", sa.String(length=255), nullable=False),
        sa.Column("name_normalized", sa.String(length=255), nullable=False),
        sa.Column("abbreviation", sa.String(length=30), nullable=True),
        sa.Column(
            "country_id",
            sa.Integer(),
            sa.ForeignKey("countries.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "institution_type",
            sa.String(length=60),
            nullable=False,
            server_default=sa.text("'university'"),
        ),
        sa.Column(
            "ownership",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'unknown'"),
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("established_year", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'active'"),
        ),
        sa.Column(
            "verification_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'unverified'"),
        ),
        sa.Column("evidence_level", sa.String(length=40), nullable=True),
        sa.Column("primary_website", sa.String(length=500), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("alternative_names", StringArray(), nullable=False),
        sa.Column("former_names", StringArray(), nullable=False),
        sa.Column("official_languages", StringArray(), nullable=False),
        sa.Column("emails", StringArray(), nullable=False),
        sa.Column("postal_address", sa.String(length=255), nullable=True),
        sa.Column("social_urls", StringArray(), nullable=False),
        sa.Column(
            "parent_institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_source_access_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_institutions_aua_id", "institutions", ["aua_id"], unique=True)
    op.create_index(
        "ix_institutions_legacy_university_id",
        "institutions",
        ["legacy_university_id"],
        unique=True,
    )
    op.create_index("ix_institutions_slug", "institutions", ["slug"], unique=True)
    op.create_index("ix_institutions_name", "institutions", ["name"])
    op.create_index("ix_institutions_name_normalized", "institutions", ["name_normalized"])
    op.create_index("ix_institutions_abbreviation", "institutions", ["abbreviation"])
    op.create_index("ix_institutions_country_id", "institutions", ["country_id"])
    op.create_index("ix_institutions_institution_type", "institutions", ["institution_type"])
    op.create_index("ix_institutions_ownership", "institutions", ["ownership"])
    op.create_index("ix_institutions_established_year", "institutions", ["established_year"])
    op.create_index("ix_institutions_status", "institutions", ["status"])
    op.create_index("ix_institutions_verification_status", "institutions", ["verification_status"])
    op.create_index(
        "ix_institutions_parent_institution_id", "institutions", ["parent_institution_id"]
    )
    op.create_index("ix_institutions_is_active", "institutions", ["is_active"])

    op.create_table(
        "campuses",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "campus_type", sa.String(length=40), nullable=False, server_default=sa.text("'main'")
        ),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("city_normalized", sa.String(length=100), nullable=False),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("is_main_campus", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "status", sa.String(length=30), nullable=False, server_default=sa.text("'active'")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_campuses_institution_id", "campuses", ["institution_id"])
    op.create_index("ix_campuses_city", "campuses", ["city"])
    op.create_index("ix_campuses_city_normalized", "campuses", ["city_normalized"])
    op.create_index("ix_campuses_region", "campuses", ["region"])
    op.create_index("ix_campuses_latitude", "campuses", ["latitude"])
    op.create_index("ix_campuses_longitude", "campuses", ["longitude"])
    op.create_index("ix_campuses_is_main_campus", "campuses", ["is_main_campus"])

    op.create_table(
        "domains",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column(
            "domain_type",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'primary'"),
        ),
        sa.Column(
            "verification_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'unverified'"),
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("institution_id", "domain", name="uq_domains_institution_domain"),
    )
    op.create_index("ix_domains_institution_id", "domains", ["institution_id"])
    op.create_index("ix_domains_domain", "domains", ["domain"])
    op.create_index("ix_domains_verification_status", "domains", ["verification_status"])
    op.create_index("ix_domains_is_primary", "domains", ["is_primary"])
    op.create_index("ix_domains_source_id", "domains", ["source_id"])

    op.create_table(
        "accreditation_records",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "authority_id",
            sa.String(length=36),
            sa.ForeignKey("regulatory_authorities.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'not_verified'"),
        ),
        sa.Column("accreditation_type", sa.String(length=120), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_accreditation_records_institution_id", "accreditation_records", ["institution_id"]
    )
    op.create_index(
        "ix_accreditation_records_authority_id", "accreditation_records", ["authority_id"]
    )
    op.create_index("ix_accreditation_records_status", "accreditation_records", ["status"])
    op.create_index("ix_accreditation_records_source_id", "accreditation_records", ["source_id"])

    op.create_table(
        "institution_sources",
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "claim_scope", sa.String(length=80), nullable=False, server_default=sa.text("'general'")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "institution_identifiers",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scheme", sa.String(length=40), nullable=False),
        sa.Column("identifier_value", sa.String(length=120), nullable=False),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "scheme", "identifier_value", name="uq_institution_identifiers_scheme_value"
        ),
    )
    op.create_index(
        "ix_institution_identifiers_institution_id", "institution_identifiers", ["institution_id"]
    )
    op.create_index("ix_institution_identifiers_scheme", "institution_identifiers", ["scheme"])
    op.create_index(
        "ix_institution_identifiers_identifier_value",
        "institution_identifiers",
        ["identifier_value"],
    )

    op.create_table(
        "institution_mergers",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "source_institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_institution_mergers_source_institution_id",
        "institution_mergers",
        ["source_institution_id"],
    )
    op.create_index(
        "ix_institution_mergers_target_institution_id",
        "institution_mergers",
        ["target_institution_id"],
    )

    op.create_table(
        "change_logs",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column(
            "institution_id",
            sa.String(length=36),
            sa.ForeignKey("institutions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("field_name", sa.String(length=80), nullable=False),
        sa.Column("previous_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column(
            "changed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "source_id",
            sa.String(length=36),
            sa.ForeignKey("sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "actor", sa.String(length=120), nullable=False, server_default=sa.text("'system'")
        ),
        sa.Column(
            "review_status",
            sa.String(length=30),
            nullable=False,
            server_default=sa.text("'approved'"),
        ),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_change_logs_entity_type", "change_logs", ["entity_type"])
    op.create_index("ix_change_logs_entity_id", "change_logs", ["entity_id"])
    op.create_index("ix_change_logs_institution_id", "change_logs", ["institution_id"])
    op.create_index("ix_change_logs_changed_at", "change_logs", ["changed_at"])
    op.create_index("ix_change_logs_is_public", "change_logs", ["is_public"])


def downgrade() -> None:
    op.drop_table("change_logs")
    op.drop_table("institution_mergers")
    op.drop_table("institution_identifiers")
    op.drop_table("institution_sources")
    op.drop_table("accreditation_records")
    op.drop_table("domains")
    op.drop_table("campuses")
    op.drop_table("institutions")
    op.drop_table("regulatory_authorities")
    op.drop_table("sources")
    op.drop_table("countries")
