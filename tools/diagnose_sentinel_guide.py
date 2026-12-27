# SPDX-License-Identifier: Apache-2.0
"""Identify where the pinned guide response was refused. Never override that decision."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import verify_sentinel_guide as guide

DECISION = guide.ROOT / "conductor/verification/track22-sentinel-guide-20261227/decision.json"
DECISION_SHA256 = "e8c940b43c99fe2150202c879afa504cf51b378c8ebab1c1bb9dc8ed931782f4"


def edition():
    raw = DECISION.read_bytes()
    if sha256(raw).hexdigest() != DECISION_SHA256:
        raise ValueError("changed readback decision")
    d = json.loads(raw)
    prior = d["common_result"]
    legal, page = prior["observations"]
    if (prior["status"] != "product_guide_unverified" or prior["terms_exact"] is not True
            or page["id"] != guide.PRODUCT or page["error"] != "unrecognised_page"
            or page["url_sha256"] != sha256(guide.reference().encode()).hexdigest()
            or legal["observed_sha256"] != guide.intake.jasper_references()[0].digest
            or [a["conclusion"] for a in d["attempts"]] != ["failure", "failure"]):
        raise ValueError("not the reviewed refusal")
    return page["observed_bytes"], page["observed_sha256"]


def refusal(raw):
    try:
        guide.screen(raw)
    except (ValueError, AssertionError, RecursionError) as exc:
        return {"different product heading": "heading", "unsupported element": "element",
                "unbalanced guide": "structure", "ambiguous guide structure": "structure",
                "unexpected document declaration": "declaration",
                "nested heading or block in a heading": "heading_structure",
                "ambiguous self-closing element": "self_closing",
                "expected a complete guide with one heading": "incomplete_or_heading_count",
                "error page or challenge": "challenge"}.get(str(exc), "other")
    raise ValueError("prior refusal not reproduced")


def inspect_tree(root):
    """Summarise a separately parsed tree. Do not retain words, links or error messages."""
    body = root.find("body")
    if body is None:
        raise ValueError("missing document body")
    runs, headings, fragments, ordered = [], [], [], []
    direct = broken_heading = False

    def flush():
        if fragments:
            block = " ".join("".join(fragments).casefold().split())
            ordered.append(block)
            runs.append(block)
            fragments.clear()

    def walk(node, depth, heading=None, in_title=False):
        nonlocal direct, broken_heading
        if depth > 128:
            raise ValueError("excessive tree depth")
        tag = node.tag
        if not isinstance(tag, str):
            return
        if heading is not None and tag not in guide.Guide.inline:
            broken_heading = True
        boundary = tag in guide.Guide.blocks and tag not in guide.Guide.inline
        if boundary:
            flush()
            if heading is not None:
                heading.append(" ")
        if tag.startswith("{") or tag in guide.Guide.inert | {"math"}:
            return
        in_title = in_title or tag in guide.Guide.titles
        if tag == "h1":
            heading = []
            headings.append(heading)
        if tag == "a" and not in_title:
            direct |= node.get("href") in (guide.LICENCE, guide.LICENCE+"deed.en", guide.LICENCE+"legalcode.en")
        target = fragments if heading is None else heading
        target.append(node.text or "")
        for child in node:
            walk(child, depth+1, heading, in_title)
            target.append(child.tail or "")
        if tag == "h1":
            ordered.append("".join(heading))
        if boundary:
            flush()
            if heading is not None and tag != "h1":
                heading.append(" ")

    walk(body, 0)
    flush()
    labels = [re.sub(r"\W+", " ", "".join(x).casefold()).strip() for x in headings]
    exact = not broken_heading and len(labels)==1 and re.fullmatch(guide.TITLE, labels[0]) is not None
    return dict(body_headings=len(labels), matching_heading=exact, literal_link=direct,
                challenge_signal=bool(guide.error_page(root.findtext("head/title", ""), ordered)),
                indicator_count=sum(any(re.search(expr, run) for run in runs) for expr in guide.MARKERS.values()))


def parse(raw):
    import html5lib

    if html5lib.__version__ != "1.1":
        raise ValueError("different HTML parser")
    parser = html5lib.HTMLParser(namespaceHTMLElements=False)
    tree = parser.parse(raw.decode("utf-8-sig"))
    return dict(tree=inspect_tree(tree), parse_errors=len(parser.errors))


def read_locked(raw):
    if (len(raw), sha256(raw).hexdigest()) != edition():
        raise ValueError("reader disabled for different bytes")
    reason = refusal(raw)
    try:
        return dict(original_refusal=reason, **parse(raw))
    except (ImportError, RuntimeError, OSError, LookupError) as exc:
        raise ValueError("alternate reader unavailable") from exc


def check(scratch, receipt, identity):
    size, digest = edition()
    legal = guide.intake.jasper_references()[0]
    page = dict(id=guide.PRODUCT, url_sha256=sha256(guide.reference().encode()).hexdigest(),
                expected_bytes=size, expected_sha256=digest, requested=False)
    r = dict(identity, source="dea-sentinel-readback", prior_decision_sha256=DECISION_SHA256,
             observations=[{"id": legal.name}, page], parser="html5lib 1.1", diagnostic=None,
             source_exact=False, guide_verified=False, terms_exact=False, care_approval=False,
             calibration_authorised=False, publication_authorised=False, analytical_admission=False,
             redistribution_authorised=False, catalogue_requests=0, raster_requests=0, hub_bytes_uploaded=0)

    def save(status):
        r["status"] = status
        tmp = scratch / "readback.tmp"
        tmp.write_text(json.dumps(r, sort_keys=True, indent=2)+"\n", encoding="utf-8")
        tmp.replace(receipt)

    save("legal_code_pending")
    terms = guide.intake.observe(legal, scratch)
    r["observations"][0] = terms
    if terms["exact"] is not True:
        save("legal_code_unverified")
        return 1
    r["terms_exact"] = page["requested"] = True
    save("readback_pending")
    r["observations"][1], r["diagnostic"] = guide.observe(page, scratch, reader=read_locked)
    if r["diagnostic"] is None:
        save("readback_incomplete")
        return 1
    save("readback_diagnostics_only")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("no arguments expected")
    raise SystemExit(check(*guide.intake.trusted_dispatch()))
