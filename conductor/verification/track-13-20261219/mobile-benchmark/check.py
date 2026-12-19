# SPDX-License-Identifier: Apache-2.0
"""Replay the printed sample units on PDF pages 2 and 10. No individual data."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


EXPECTED = "ad9de1bf780fa477b7f35f492ddd7aaac57b5bce006ec03187ab2aeacb27101f"


def single(pattern, text):
    match, = re.findall(pattern, text)
    return match


def summary(text):
    pages = [" ".join(page.split()) for page in text.split("\f") if page.strip()]
    if len(pages) != 11 or "Telstra Australia" not in pages[0]:
        raise ValueError
    method, outcomes = pages[1], pages[9]
    counts = single(r"Samples ([\d,]+) Voice Samples ([\d,]+) Voice OTT Samples ([\d,]+) Data Samples", method)
    weeks = single(r"CW(\d+) 2026 and CW(\d+) 2026", method)
    dates = single(r"Dates (\d\d)\.11\.2026 – (\d\d)\.11\.2026", method)
    if not all(item in method for item in (
        "outdoor drive tests and walk tests", "HTTP UL datastream 7s", "HTTP 5MB UL fixed file transfer"
    )):
        raise ValueError
    if not all(item in outcomes for item in ("Data Service KPI overview", "Crowd KPI overview",
                                              "Gaming class", "Latency Web")):
        raise ValueError
    return {
        "dedicated_dates": ["2026-11-" + day for day in dates],
        "crowd_calendar_weeks": list(map(int, weeks)),
        "sample_categories": dict(zip(("voice", "voice_ott", "data"),
                                      (int(x.replace(",", "")) for x in counts), strict=True)),
    }


def check(path, reader):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != 3026666:
        raise ValueError
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError
    # Use the same bytes that passed the digest check. The publishing layout,
    # route map and meaning of each measure still require visual inspection.
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "source.pdf").write_bytes(raw)
        command = (["pdftotext", "-raw", "source.pdf", "-"] if reader == "poppler" else
                   ["mutool", "draw", "-q", "-F", "txt", "-o", "-", "source.pdf"])
        run = subprocess.run(command, cwd=folder, timeout=40, capture_output=True, check=True)
        return summary(run.stdout.decode("utf-8"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reader", choices=("poppler", "mupdf"), required=True)
    cli.add_argument("--pdf", type=Path, required=True)
    args = cli.parse_args()
    try:
        value = check(args.pdf, args.reader)
    except (ValueError, OSError, subprocess.SubprocessError):
        cli.error("source, reader or printed units did not pass")
    print(json.dumps(value, sort_keys=True, indent=2))
