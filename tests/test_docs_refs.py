"""Verification tests for Research Audit docs, URL/DOI provenance, and YAML configs."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

ALLOWED_SEED_URLS = {
    "https://www.nrel.gov/docs/fy09osti/38060.pdf",
    "https://docs.nlr.gov/docs/fy09osti/38060.pdf",
    "https://github.com/OpenFAST/r-test",
    "https://escholarship.org/content/qt0rs902zv/qt0rs902zv.pdf",
    "https://wes.copernicus.org/articles/7/2491/2022/",
    "https://www.mdpi.com/1996-1073/18/13/3319",
    "https://vbn.aau.dk/files/682323073/PHD_SMH.pdf",
    "https://orbit.dtu.dk/files/238027930/75698.pdf",
    "https://www.mdpi.com/2077-1312/11/1/75",
    "https://wes.copernicus.org/preprints/wes-2025-285/wes-2025-285.pdf",
    "https://www.emerald.com/ec/article/doi/10.1108/EC-04-2025-0356/1413391/Modeling-and-analysis-of-wind-turbine-blades-with",
    "https://docs.nlr.gov/docs/fy23osti/83156.pdf",
    "https://wes.copernicus.org/articles/10/3045/2025/",
    "https://www.researchgate.net/publication/404240346_A_machine_learning-driven_surrogate_modeling_approach_for_the_structural_optimization_of_hybrid_composite_wind_turbine_blades",
    "https://jtam.pl/Surrogate-based-optimization-of-the-layup-of-a-laminated-composite-wind-turbine-blade,150299,0,2.html",
    "https://www.emerald.com/ec/article/43/7/2764/1278296/An-application-of-machine-learning-techniques-in",
    "https://www.mdpi.com/2079-6412/15/3/325",
    "https://ethz.ch/content/dam/ethz/special-interest/baug/ibk/risk-safety-and-uncertainty-dam/publications/reports/RSUQ-2026-001A.pdf",
    "https://arxiv.org/html/2510.08582v6",
}

ALLOWED_SEED_DOIS = {
    "10.1080/0305215X.2012.743533",
    "10.1016/j.compstruct.2016.12.037",
    "10.1016/j.renene.2024.120122",
    "10.48550/arXiv.2107.07511",
    "10.1108/EC-04-2025-0356",
}

URL_RE = re.compile(r"https?://[^\s\)\]>\"'`]+")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")


def _allowed_manifest_urls() -> set[str]:
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    urls = set()
    for entry in manifest.get("entries", []):
        u = entry.get("source_url") or entry.get("url")
        if u:
            urls.add(u.rstrip(".,;"))
    return urls


def test_research_audit_files_exist() -> None:
    expected = [
        "docs/STATE_OF_THE_ART_SYNTHESIS.md",
        "docs/LITERATURE_MATRIX.md",
        "docs/FOCUS_AND_NOVELTY_BOUNDARIES.md",
        "configs/reference_benchmarks.yaml",
        "artifacts/logs/lit_extract.log",
    ]
    for rel in expected:
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 200, f"Missing or empty: {rel}"


def test_all_doc_urls_and_dois_are_verified() -> None:
    allowed_urls = ALLOWED_SEED_URLS | _allowed_manifest_urls()
    for doc_name in (
        "STATE_OF_THE_ART_SYNTHESIS.md",
        "LITERATURE_MATRIX.md",
        "FOCUS_AND_NOVELTY_BOUNDARIES.md",
    ):
        text = (ROOT / "docs" / doc_name).read_text(encoding="utf-8")
        found_urls = {u.rstrip(".,;") for u in URL_RE.findall(text)}
        unknown_urls = found_urls - allowed_urls
        assert not unknown_urls, f"Unverified URLs in {doc_name}: {sorted(unknown_urls)}"

        # Ignore DOIs embedded inside already-verified URLs
        text_no_urls = URL_RE.sub("", text)
        found_dois = {d.rstrip(".,;") for d in DOI_RE.findall(text_no_urls)}
        unknown_dois = found_dois - ALLOWED_SEED_DOIS
        assert not unknown_dois, f"Unverified DOIs in {doc_name}: {sorted(unknown_dois)}"


def test_all_yaml_configs_parse_and_have_provenance() -> None:
    required_configs = [
        "reference_benchmarks.yaml",
        "loads_iec.yaml",
        "safety_factors.yaml",
        "materials_fatigue.yaml",
        "materials_dfm.yaml",
        "lca_factors.yaml",
        "conformal_opt.yaml",
    ]
    for name in required_configs:
        path = ROOT / "configs" / name
        assert path.is_file(), f"Missing config: {name}"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict) and data.get("schema_version") == "1.0"

    ref_text = (ROOT / "configs" / "reference_benchmarks.yaml").read_text(encoding="utf-8")
    ref = yaml.safe_load(ref_text)
    assert "SI" in ref["unit_system"]
    assert ref["nrel_5mw_baseline"]["blade_length_m"]["value"] == 61.5
    assert ref["nrel_5mw_baseline"]["blade_length_m"]["status"] == "verified"
    assert ref["nrel_5mw_baseline"]["blade_mass_kg"]["value"] == 17740.0

    loads = yaml.safe_load((ROOT / "configs" / "loads_iec.yaml").read_text(encoding="utf-8"))
    l4 = loads["load_cases"]["L4"]
    assert l4["allow_in_training"] is False
    assert l4["allow_in_tuning"] is False
    assert l4["allow_in_scaling"] is False
    assert loads["load_cases"]["L5"]["allow_in_training"] is False

    copt = yaml.safe_load((ROOT / "configs" / "conformal_opt.yaml").read_text(encoding="utf-8"))
    assert copt["conformal_uq"]["alpha"] == 0.10
