from __future__ import annotations

from enum import StrEnum


class InstitutionType(StrEnum):
    university = "university"
    university_college = "university_college"
    technical_university = "technical_university"
    polytechnic = "polytechnic"
    college_of_higher_education = "college_of_higher_education"
    specialised_higher_education_institution = "specialised_higher_education_institution"
    other_recognised_higher_education_institution = "other_recognised_higher_education_institution"


class OwnershipType(StrEnum):
    public = "public"
    private = "private"
    religious = "religious"
    military = "military"
    other = "other"
    unknown = "unknown"


class InstitutionStatus(StrEnum):
    active = "active"
    inactive = "inactive"
    closed = "closed"
    merged = "merged"
    proposed = "proposed"


class VerificationStatus(StrEnum):
    verified = "verified"
    partially_verified = "partially_verified"
    unverified = "unverified"
    disputed = "disputed"
    inactive = "inactive"


class EvidenceLevel(StrEnum):
    official_regulator = "official_regulator"
    official_institution = "official_institution"
    government_publication = "government_publication"
    trusted_secondary_source = "trusted_secondary_source"
    community_submission = "community_submission"


class CampusType(StrEnum):
    main = "main"
    branch = "branch"
    regional = "regional"
    study_centre = "study_centre"
    teaching_hospital = "teaching_hospital"
    research_station = "research_station"
    other = "other"


class DomainType(StrEnum):
    primary = "primary"
    secondary = "secondary"
    former = "former"
    official_subdomain = "official_subdomain"


class DomainVerificationStatus(StrEnum):
    verified = "verified"
    unverified = "unverified"
    disputed = "disputed"
    retired = "retired"


class AccreditationStatus(StrEnum):
    accredited = "accredited"
    provisionally_accredited = "provisionally_accredited"
    registered = "registered"
    recognised = "recognised"
    suspended = "suspended"
    revoked = "revoked"
    expired = "expired"
    not_verified = "not_verified"
    unknown = "unknown"


class AuthorityType(StrEnum):
    national_council = "national_council"
    accreditation_agency = "accreditation_agency"
    ministry = "ministry"
    tvet_regulator = "tvet_regulator"
    professional_body = "professional_body"
    other = "other"


class SourceType(StrEnum):
    official_government = "official_government"
    regulatory_authority = "regulatory_authority"
    official_institution = "official_institution"
    trusted_third_party = "trusted_third_party"
    community_submission = "community_submission"


class ReviewStatus(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    auto_applied = "auto_applied"


class CoverageStatus(StrEnum):
    published = "published"
    partial = "partial"
    source_mapped = "source_mapped"
    not_started = "not_started"
