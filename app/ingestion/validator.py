from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.catalog.datapack import CountryDataPack, CountrySourceRegister, InstitutionPackEntry
from app.catalog.enums import DomainVerificationStatus
from app.ingestion.duplicates import DuplicateCandidate, detect_duplicates


@dataclass
class ValidationReport:
    countries_count: int = 0
    registers_validated: int = 0
    packs_validated: int = 0
    institutions_validated: int = 0
    errors: list[str] = field(default_factory=list)
    duplicate_candidates: list[DuplicateCandidate] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def load_source_register(register_path: Path) -> CountrySourceRegister:
    raw = json.loads(register_path.read_text(encoding="utf-8"))
    return CountrySourceRegister.model_validate(raw)


def load_country_pack(pack_dir: Path) -> CountryDataPack:
    metadata = json.loads((pack_dir / "metadata.json").read_text(encoding="utf-8"))
    sources = json.loads((pack_dir / "sources.json").read_text(encoding="utf-8"))
    institutions = json.loads((pack_dir / "institutions.json").read_text(encoding="utf-8"))
    return CountryDataPack.model_validate(
        {
            "metadata": metadata,
            "sources": sources,
            "institutions": institutions,
        }
    )


def validate_all_data_packs(data_root: Path) -> ValidationReport:
    """Validate country reference data, source registers, and all country data packs offline."""
    report = ValidationReport()

    countries_file = data_root / "countries.json"
    if not countries_file.is_file():
        report.errors.append(f"Missing countries reference file: {countries_file}")
        return report

    countries_raw = json.loads(countries_file.read_text(encoding="utf-8"))
    valid_alpha2 = {item["alpha2"] for item in countries_raw}
    report.countries_count = len(valid_alpha2)
    if report.countries_count != 54:
        report.errors.append(f"Expected 54 African countries, found {report.countries_count}")

    # Validate source registers
    registers_dir = data_root / "sources" / "countries"
    if registers_dir.is_dir():
        for reg_path in sorted(registers_dir.glob("*.json")):
            try:
                reg = load_source_register(reg_path)
                if reg.country not in valid_alpha2:
                    report.errors.append(
                        f"{reg_path.name}: country {reg.country!r} is not in data/countries.json"
                    )
                if reg.country != reg_path.stem:
                    report.errors.append(
                        f"{reg_path.name}: filename stem must match country code {reg.country!r}"
                    )
                report.registers_validated += 1
            except Exception as exc:
                report.errors.append(f"{reg_path.name}: {exc}")

    # Validate country packs and cross-country global uniqueness
    packs_dir = data_root / "countries"
    all_institutions: list[InstitutionPackEntry] = []
    global_aua_ids: set[str] = set()
    global_slugs: set[str] = set()
    primary_domain_owners: dict[str, str] = {}

    if packs_dir.is_dir():
        for pack_dir in sorted(p for p in packs_dir.iterdir() if p.is_dir()):
            code = pack_dir.name
            if code not in valid_alpha2:
                report.errors.append(f"Pack directory {code!r} is not a valid African ISO alpha-2")
                continue
            if not (pack_dir / "README.md").is_file():
                report.errors.append(f"Country pack {code} is missing README.md")
            try:
                pack = load_country_pack(pack_dir)
            except Exception as exc:
                report.errors.append(f"Country pack {code}: {exc}")
                continue

            if pack.metadata.country != code:
                report.errors.append(
                    f"Country pack {code}: metadata.country {pack.metadata.country!r} != {code!r}"
                )

            report.packs_validated += 1
            for inst in pack.institutions:
                report.institutions_validated += 1
                all_institutions.append(inst)

                if inst.aua_id in global_aua_ids:
                    report.errors.append(f"Duplicate global aua_id: {inst.aua_id}")
                global_aua_ids.add(inst.aua_id)

                if inst.slug in global_slugs:
                    report.errors.append(f"Duplicate global slug: {inst.slug}")
                global_slugs.add(inst.slug)

                for dom in inst.domains:
                    if (
                        dom.is_primary
                        and dom.verification_status != DomainVerificationStatus.disputed
                    ):
                        prev = primary_domain_owners.get(dom.domain)
                        if prev is not None and prev != inst.aua_id:
                            report.errors.append(
                                f"Contradictory primary domain {dom.domain!r}: "
                                f"claimed by both {prev} and {inst.aua_id}"
                            )
                        else:
                            primary_domain_owners[dom.domain] = inst.aua_id

    report.duplicate_candidates = detect_duplicates(all_institutions)
    return report
