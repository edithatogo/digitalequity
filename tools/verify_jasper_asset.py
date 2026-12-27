# SPDX-License-Identifier: Apache-2.0
"""A second reading of four physical pages in the locked later annual report."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unicodedata import normalize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import verify_jasper_reports as annual

PAGES = {"rights": 2, "submission": 4, "period": 50, "asset": 73}
READER = {"pypdfium2": "5.13.0", "pdfium": "153.0.7999.0"}


def decode(raw):
    import pypdfium2 as pdf

    if dict(pypdfium2=str(pdf.PYPDFIUM_INFO), pdfium=str(pdf.PDFIUM_INFO)) != READER:
        raise ValueError("different PDFium build")
    with pdf.PdfDocument(raw) as report:
        if len(report) != 101:
            raise ValueError("different page count")
        pages = {}
        for key, number in PAGES.items():
            page = report[number-1]
            text = page.get_textpage()
            try:
                pages[key] = text.get_text_bounded()
            finally:
                text.close()
                page.close()
        return pages


def require_one(text, phrase):
    match = list(re.finditer(r"\b" + phrase + r"\b", text))
    if len(match) != 1:
        raise ValueError("missing or repeated anchor")
    return match[0]


def agreement(pages, reported):
    """Independently check the reported predicates and every non-observation."""
    if pages.keys() != PAGES.keys():
        raise ValueError("different passage set")
    # PDFium may join letters into a ligature or separate words across lines.
    text = {k: " ".join(re.findall(r"\w+", normalize("NFKC", s).casefold()))
            for k, s in pages.items()}
    require_one(text["rights"], "cc by 4 0 international")
    require_one(text["submission"], "2 september 2025")
    require_one(text["period"], "for the year ending 30 june 2025")
    asset = text["asset"]
    damage = require_one(asset, "in december 2023 tropical cyclone jasper and subsequent flooding "
                         "caused significant damage to all nine built assets located in wujal wujal")
    notice = require_one(asset, r"on the ([0-9]{1,2}) may 2025 wujal wujal aboriginal shire council "
                         "wwasc formally advised tchhs")
    site = require_one(asset, r"it had re zoned the phcc and housing land lot (sp[0-9]{6}) "
                       "as an environmental management area")
    rebuild = require_one(asset, "tchhs is no longer permitted to rebuild on this site")
    accounting = require_one(asset, "the remaining carrying values of the associated assets "
                             "were written off in full")
    helipad = require_one(asset, r"the helipad located on lot (sp[0-9]{6}) remains in operational use")
    positions = [m.start() for m in (damage, notice, site, rebuild, accounting, helipad)]
    day = int(notice[1])
    if not 1 <= day <= 31 or site[1] != helipad[1] or positions != sorted(positions):
        raise ValueError("notice, site or order disagrees")
    expected = dict(
        scope="Reported Wujal Wujal PHCC and housing site disposition; separate helipad exception",
        evidence_class="reported_asset_disposition", reporting_period_end="2025-06-30",
        document_submission_date="2025-09-02", timezone=None, damaged_built_assets_reported=9,
        damage_context_month="2023-12", site_reference_as_printed=site[1].upper(),
        resolved_cadastral_identity=None, asset_ids=None,
        council_notice=dict(reported_communication_date=f"2025-05-{day:02d}",
                            rezoning_effective_date=None, original_instrument_admitted=False),
        rebuilding_reported_not_permitted=True,
        accounting=dict(associated_remaining_carrying_values_written_off=True,
                        written_off_asset_count=None, write_off_date=None),
        helipad=dict(reported_in_operational_use=True, observed_at=None,
                     continuous_availability=None, clinical_capacity=None),
        clinical_restoration_at=None, population_support=None, travel_support=None,
        empirical_validation_eligible=False,
        unsupported_metrics=dict.fromkeys(("interruption_hours", "healthcare_accessibility_loss",
                                           "person_hours", "recovery_rate", "redundancy",
                                           "regional_resilience", "telecom_restoration_at",
                                           "network_reliability")))
    if json.dumps(expected, sort_keys=True) != json.dumps(reported, sort_keys=True, allow_nan=False):
        raise ValueError("different evidence or an unsupported inference")
    return dict(matched=True, page_sha256={k: sha256(v.encode()).hexdigest() for k, v in text.items()})


def compare(edition, folder):
    run = annual.replay(edition, folder)
    if run.returncode or run.stderr or sha256(run.stdout).hexdigest() != edition.verified_output:
        raise ValueError("original output did not match")
    source, = edition.sources
    raw = annual.prior.read_edition(folder / source["path"], source["bytes"], source["sha256"])
    return agreement(decode(raw), json.loads(run.stdout)["evidence"])


def check(scratch, receipt, identity):
    _, later = annual.editions()
    source, = later.sources
    if (source["id"] != "tchhs2025" or later.mode != "health-disposition"
            or annual.prior.disposition_plan()["pages"] != PAGES):
        raise ValueError("unexpected edition")
    report = dict(identity, source="jasper-asset-review", reader=READER,
                  lock_sha256=later.lock_sha256, expected_cli_sha256=later.verified_output,
                  source_exact=False, terms_exact=False, observations=[], comparison=None,
                  care_approval=False, restoration_time_identified=False, analytical_admission=False,
                  empirical_validation=False, publication_authorised=False,
                  redistribution_authorised=False, hub_bytes_uploaded=0)

    def save(status):
        report["status"] = status
        tmp = scratch / "asset-review.tmp"
        tmp.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        tmp.replace(receipt)

    save("asset_review_pending")
    with TemporaryDirectory(dir=scratch) as tmp:
        folder = Path(tmp)
        row = annual.identify(source, folder)
        report["observations"].append(row)
        if row["exact"] is True:
            report["source_exact"] = True
            save("asset_reader_pending")
            try:
                report["comparison"] = compare(later, folder)
            except (ValueError, OSError, LookupError, RuntimeError, subprocess.TimeoutExpired, ImportError):
                save("asset_review_incomplete")
                return 1
            report["terms_exact"] = True
            save("asset_comparison_only")
            return 0
    save("asset_review_incomplete")
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(check(*annual.intake.trusted_dispatch()))
