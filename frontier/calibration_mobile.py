# SPDX-License-Identifier: Apache-2.0
"""A closed synthetic comparison for the paired mobile protocol."""
from fractions import Fraction
from hashlib import sha256
import json
from statistics import mean

from tools.calibration_protocol import check_rows, require


# In each block take the four outdoor tiers in order. Each digit
# records the invented indoor tier for one repeated visit.
BLOCKS = {
    "trainA1": ("00", "01", "11", "12"),
    "trainA2": ("0010", "1010", "0122", "1123"),
    "trainA3": ("000101", "000210", "011212", "001223"),
    "trainB1": ("00", "11", "22", "23"),
    "trainB2": ("0001", "1011", "1222", "2223"),
    "trainB3": ("010001", "101211", "121222", "332323"),
    "testA1": ("00", "10", "21", "21"),
    "testA2": ("0000", "1000", "0121", "1212"),
    "testA3": ("010100", "001011", "110122", "122223"),
    "testB1": ("00", "11", "22", "33"),
    "testB2": ("0000", "1111", "2221", "3332"),
    "testB3": ("000000", "111211", "221222", "332333"),
}
LIMITS = ((3, 150_000), (5, 100_000), (10, 50_000))
PLAN = dict(schema_version="0.1.0-draft", study="fictional-AU-mobile", family="mobile",
            geography_type="invented", geography_vintage="fixed",
            training_blocks=[b for b in BLOCKS if b.startswith("train")],
            holdout_blocks=[b for b in BLOCKS if b.startswith("test")],
            max_pair_seconds=30, frozen_at="2023-12-01T00:00:00Z",
            training_start="2024-01-01T00:00:00Z", holdout_start="2024-02-01T00:00:00Z",
            holdout_end="2024-03-01T00:00:00Z")
TRAINING = "c5b8dc58c8498e0308283b36c2a75bb4001441fb96225c9f55da4ba14be4ea65"


def _tier(row):
    return sum(8 * row["upload_bytes"] >= rate * row["upload_duration_us"]
               and row["rtt_us"] <= latency for rate, latency in LIMITS)


def _reading(level, visit):
    # First visit at both cutoffs, others just outside one next threshold.
    if level == 3 or visit % 3 == 0:
        speed, delay = LIMITS[level - 1] if level else (0, 150_001)
        return speed * 100_000, delay
    speed, delay = LIMITS[level]
    return (speed * 100_000 - 1, 50_000) if visit % 3 == 1 else (1_000_000, delay + 1)


def _rows(group):
    month = 1 if group == "training" else 2
    for block in PLAN[group + "_blocks"]:
        for outdoor, results in enumerate(BLOCKS[block]):
            for visit, indoor in enumerate(results):
                pair = f"{block}-{outdoor}-{visit}"
                for index, (position, level) in enumerate((("outdoor", outdoor), ("indoor", int(indoor)))):
                    size, rtt = _reading(level, visit)
                    second = 10 * ((index + visit) % 2)
                    yield dict(block=block, cluster=block, instrument_token="unit-" + block,
                               site="site-" + block, instrument_class="fixture", endpoint="test-only",
                               host="test-host", operator="test-network", technology="synthetic",
                               method="direct_upload_and_round_trip", pair=pair, position=position,
                               id=pair + "-" + position,
                               at=f"2024-{month:02d}-{visit+2:02d}T11:{outdoor:02d}:{second:02d}Z",
                               upload_mbps=8 * size / 800_000, upload_duration_us=800_000,
                               upload_bytes=size, episode_seconds=2,
                               probe_start_us=20, probe_end_us=20 + rtt, rtt_us=rtt)


def _packet(rows):
    return dict(study=PLAN["study"], family="mobile", kind="synthetic", rows=rows)


def _decode(group, packet):
    require(packet.get("kind") == "synthetic", "fixture only")
    counts, _ = check_rows(PLAN, packet)
    require(counts[group] == 96 and sum(counts.values()) == 96, "incomplete split")
    expected = {row["id"]: row for row in _rows(group)}
    pairs = {}
    for row in packet["rows"]:
        require(row == expected.get(row["id"]), "changed synthetic observation")
        pairs.setdefault((row["block"], row["pair"]), {})[row["position"]] = _tier(row)
    cells = {}
    for (block, _), levels in sorted(pairs.items()):
        cells.setdefault(block, []).append((levels["outdoor"], levels["indoor"]))
    return cells


def _blocks(rows, stratum, exclude):
    return [group for block, group in rows.items() if block[-2] == stratum and block != exclude]


def _train(rows, exclude):
    predictions = {}
    for z in "AB":
        groups = _blocks(rows, z, exclude)
        # Equal clusters. Within each cluster condition on the outdoor tier.
        predictions[z] = [
            [mean(mean(Fraction(y >= step) for x, y in group if x == tier) for group in groups)
             for step in range(1, 4)] for tier in range(4)]
    return predictions


def _score(rows, fixed, exclude):
    result = {}
    for zone, probabilities in fixed.items():
        baseline, forecast, residual = [], [], []
        groups = _blocks(rows, zone, exclude)
        for j in range(3):
            raw = []
            calibrated = []
            for group in groups:
                raw.append([Fraction((y > j) - (x > j)) for x, y in group])
                calibrated.append([(y > j) - probabilities[x][j] for x, y in group])
            baseline.append(mean(mean(v * v for v in group) for group in raw))
            forecast.append(mean(mean(v * v for v in group) for group in calibrated))
            residual.append(mean(map(mean, calibrated)))
        result[zone] = dict(baseline=baseline, forecast=forecast, residual=residual,
                            ranked_change=mean(forecast) - mean(baseline))
    result["overall"] = mean(z["ranked_change"] for z in result.values())
    return result


def _encode(data):
    return json.dumps(data, sort_keys=True, default=str, separators=(",", ":")).encode("ascii")


def exercise():
    """Freeze all seven training fits before constructing the holdout."""
    training = list(_rows("training"))
    pairs = _decode("training", _packet(training))
    fits = {key: _train(pairs, key) for key in ("none", *PLAN["training_blocks"])}
    require(sha256(_encode(fits)).hexdigest() == TRAINING, "different training forecasts")
    holdout = list(_rows("holdout"))
    test = _decode("holdout", _packet(holdout))
    counts, support = check_rows(PLAN, _packet(training + holdout))
    results = {key: _score(test, fits.get(key, fits["none"]), key) for key in ("none", *BLOCKS)}
    changes = [a - b for row in results.values() for zone in "AB"
               for a, b in zip(row[zone]["forecast"], row[zone]["baseline"], strict=True)]
    return dict(epistemic_class="modelled_scenario", synthetic=True, empirical_admission=False,
                publication_authorised=False, care_approval=False, public_promotion_hold=True,
                heldout_accuracy=None, baseline_comparison=None, adequacy=None,
                indoor_status="not_estimable", population_prevalence=None, units=counts, support=support,
                improved=sum(v < 0 for v in changes), worsened=sum(v > 0 for v in changes),
                equal=changes.count(0), always_improves=all(v < 0 for v in changes),
                training_sha256=TRAINING, comparison_sha256=sha256(_encode(results)).hexdigest(),
                comparisons=json.loads(_encode(results)))
