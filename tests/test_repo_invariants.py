from __future__ import annotations

import ast
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _iter_doc_files() -> tuple[Path, ...]:
    root_docs = [
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "CONTRIBUTING.md",
        PROJECT_ROOT / "SECURITY.md",
        PROJECT_ROOT / "CHANGELOG.md",
        PROJECT_ROOT / "GOVERNANCE.md",
        PROJECT_ROOT / "CODE_OF_CONDUCT.md",
        PROJECT_ROOT / "DATA_POLICY.md",
        PROJECT_ROOT / ".github" / "pull_request_template.md",
    ]
    for folder, pattern in (
        ("docs", "*.md"),
        ("data", "README.md"),
        (".github/ISSUE_TEMPLATE", "*.yml"),
    ):
        directory = PROJECT_ROOT / folder
        if directory.exists():
            root_docs.extend(sorted(directory.rglob(pattern)))
    return tuple(p for p in root_docs if p.exists())


DOC_FILES = _iter_doc_files()
HYGIENE_FILES = (*DOC_FILES, PROJECT_ROOT / "index.html")
STALE_REFERENCES = (
    "WesleyKambale",
    "stuartelimu",
    "manage.py",
    "brew install gdal",
    ".env.sample",
    "uniapi.aiforuganda.org",
    "Ug-Universities-Api",
    "ug-universities-api",
    "ug_universities_api",
    "Uganda Universities API",
)
FORBIDDEN_PROSE_WORDS = re.compile(
    r"\b(?:harden|hardened|hardening|production-grade)\b", flags=re.IGNORECASE
)


def _iter_python_files() -> list[Path]:
    files: list[Path] = []
    for folder in ("app", "tests", "scripts", "alembic", "sdks", "examples"):
        base = PROJECT_ROOT / folder
        if base.exists():
            files.extend(sorted(base.rglob("*.py")))
    return files


def _contains_emoji(text: str) -> str | None:
    for ch in text:
        code_point = ord(ch)
        if (
            0x1F300 <= code_point <= 0x1FAFF
            or 0x2600 <= code_point <= 0x27BF
            or code_point == 0xFE0F
        ):
            return ch
    return None


def test_zero_em_or_en_dashes_across_docs_portal_and_python():
    """No em dashes or en dashes appear in documentation, portal HTML, or Python code."""
    for path in (*HYGIENE_FILES, *_iter_python_files()):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Em dash found in {path.relative_to(PROJECT_ROOT)}"
        assert "\u2013" not in text, f"En dash found in {path.relative_to(PROJECT_ROOT)}"


def test_docs_and_portal_editorial_hygiene():
    """Docs and portal contain no emojis, no forbidden phrasing, and no heading ampersands."""
    for path in HYGIENE_FILES:
        rel = path.relative_to(PROJECT_ROOT)
        text = path.read_text(encoding="utf-8")

        emoji = _contains_emoji(text)
        assert emoji is None, f"Emoji {emoji!r} found in {rel}"

        match = FORBIDDEN_PROSE_WORDS.search(text)
        assert match is None, f"Forbidden phrase {match.group(0)!r} found in {rel}"

        if path.suffix == ".md":
            for lineno, line in enumerate(text.splitlines(), 1):
                if line.startswith("#"):
                    assert "&" not in line, f"Ampersand in heading at {rel}:{lineno}: {line}"
        else:
            for fragment in re.findall(
                r"<(?:h[1-4]|nav|title)[^>]*>(.*?)</(?:h[1-4]|nav|title)>",
                text,
                flags=re.DOTALL,
            ):
                clean = re.sub(r"<[^>]+>", "", fragment)
                assert "&" not in clean, f"Ampersand in HTML heading/nav in {rel}: {clean!r}"


def test_docs_contain_no_stale_legacy_references():
    """Docs, portal, config, and app code contain no retired repository or brand names."""
    checked_paths = (
        *HYGIENE_FILES,
        PROJECT_ROOT / "pyproject.toml",
        PROJECT_ROOT / "create_db.sh",
        PROJECT_ROOT / ".github" / "workflows" / "test.yml",
        PROJECT_ROOT / ".github" / "workflows" / "docs.yml",
        *sorted((PROJECT_ROOT / "app").rglob("*.py")),
    )
    for path in checked_paths:
        rel = path.relative_to(PROJECT_ROOT)
        text = path.read_text(encoding="utf-8")
        for stale in STALE_REFERENCES:
            assert stale not in text, f"Stale reference {stale!r} found in {rel}"


def test_documentation_code_blocks_are_syntactically_valid():
    """Every fenced Python and JSON code block across README, CONTRIBUTING, and docs/ parses cleanly."""
    fence_pattern = re.compile(r"```(python|json)\n(.*?)```", flags=re.DOTALL)
    python_blocks = 0
    json_blocks = 0

    markdown_files = [
        PROJECT_ROOT / "README.md",
        PROJECT_ROOT / "CONTRIBUTING.md",
        *sorted((PROJECT_ROOT / "docs").rglob("*.md")),
    ]
    for path in markdown_files:
        text = path.read_text(encoding="utf-8")
        for lang, body in fence_pattern.findall(text):
            if lang == "python":
                ast.parse(body, filename=str(path))
                python_blocks += 1
            elif lang == "json":
                json.loads(body)
                json_blocks += 1

    assert python_blocks >= 8, "Expected Python code blocks across documentation suite"
    assert json_blocks >= 3, "Expected JSON examples across documentation suite"


def test_documented_api_reference_routes_match_live_openapi_schema():
    """Every route listed in docs/api-reference.md exists with the same HTTP method in app.openapi()."""
    from app.main import app

    spec_paths = app.openapi()["paths"]
    api_ref = (PROJECT_ROOT / "docs" / "api-reference.md").read_text(encoding="utf-8")
    route_rows = re.findall(
        r"^\|\s*`(GET|POST|PUT|PATCH|DELETE)`\s*\|\s*`([^`]+)`\s*\|", api_ref, flags=re.MULTILINE
    )
    assert len(route_rows) >= 35, "Expected full API route coverage in docs/api-reference.md"

    for method, route_path in route_rows:
        assert route_path in spec_paths, (
            f"Documented route {route_path!r} missing from live OpenAPI schema"
        )
        assert method.lower() in spec_paths[route_path], (
            f"Documented method {method} on {route_path!r} missing from live OpenAPI schema"
        )


def test_core_runtime_and_docker_isolate_sdks_and_examples():
    """Core requirements.txt and Dockerfile exclude SDK and example dependencies."""
    requirements = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")

    for disallowed in ("african-universities-api", "african-universities-js", "pytest", "leaflet"):
        assert disallowed not in requirements, f"Unexpected non-core dependency {disallowed!r}"

    assert "sdks/" not in dockerfile
    assert "examples/" not in dockerfile
    assert "sdks/" in dockerignore
    assert "examples/" in dockerignore
