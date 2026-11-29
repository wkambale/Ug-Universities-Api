from __future__ import annotations

import json
from pathlib import Path

from app.catalog.datapack import CountryDataPack, CountrySourceRegister
from app.catalog.enums import AccreditationStatus, VerificationStatus

PROJECT_ROOT = Path(__file__).resolve().parent.parent
UG_PACK_DIR = PROJECT_ROOT / "data" / "countries" / "UG"
UG_SOURCE_REGISTER = PROJECT_ROOT / "data" / "sources" / "countries" / "UG.json"


def test_uganda_source_register_is_valid():
    """data/sources/countries/UG.json conforms to CountrySourceRegister and cites NCHE."""
    raw = json.loads(UG_SOURCE_REGISTER.read_text(encoding="utf-8"))
    register = CountrySourceRegister.model_validate(raw)
    assert register.country == "UG"
    assert register.country_name == "Uganda"
    assert any(a.abbreviation == "NCHE" for a in register.authorities)
    assert len(register.sources) >= 2
    assert len(register.limitations) >= 3


def test_uganda_country_data_pack_validates_all_47_institutions_with_provenance():
    """data/countries/UG/ passes schema, provenance, coordinate, and honesty invariants."""
    metadata = json.loads((UG_PACK_DIR / "metadata.json").read_text(encoding="utf-8"))
    sources = json.loads((UG_PACK_DIR / "sources.json").read_text(encoding="utf-8"))
    institutions = json.loads((UG_PACK_DIR / "institutions.json").read_text(encoding="utf-8"))

    pack = CountryDataPack.model_validate(
        {
            "metadata": metadata,
            "sources": sources,
            "institutions": institutions,
        }
    )

    assert pack.metadata.country == "UG"
    assert len(pack.institutions) == 47
    assert (UG_PACK_DIR / "README.md").is_file()

    for inst in pack.institutions:
        assert inst.aua_id.startswith("AUA-UG-")
        assert inst.abbreviation, f"Missing abbreviation on {inst.name}"
        assert inst.source_keys, f"Missing provenance source_keys on {inst.aua_id}"
        assert len(inst.campuses) >= 1
        main_campuses = [c for c in inst.campuses if c.is_main_campus]
        assert len(main_campuses) == 1
        main = main_campuses[0]
        assert main.latitude is not None and -2.0 <= main.latitude <= 5.0
        assert main.longitude is not None and 29.0 <= main.longitude <= 36.0
        # Baseline records must not claim verified or accredited without individual NCHE evidence
        if inst.source_keys == ["ug_baseline_dataset"]:
            assert inst.verification_status == VerificationStatus.partially_verified
            assert all(a.status == AccreditationStatus.not_verified for a in inst.accreditation)
