#!/usr/bin/python3
"""Offline, dev-only checks of fixed references and synthetic geometry bytes.

Run ``/usr/bin/python3 tools/check_spatial_fixtures.py``. This requires the
system Python's installed osgeo bindings; they are not a production dependency.
Expected coordinates stay frozen: this checker never evaluates their derivation.
It does not validate Parquet containers or implement the PR-3 overlay pipeline.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value, label):
    require(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        and math.isfinite(value), f"{label}: expected a finite number"
    )
    return value


def close(actual, expected, tolerance, label):
    finite(tolerance, label)
    require(tolerance >= 0, f"{label}: negative tolerance")
    require(
        abs(finite(actual, label) - finite(expected, label)) <= tolerance,
        f"{label}: expected {expected}, obtained {actual} (tolerance {tolerance})",
    )


def load_json(path):
    def invalid_constant(value):
        raise ValueError(f"JSON: nonfinite constant {value}")
    return json.loads(path.read_text(), parse_constant=invalid_constant)


def finite_geometry(geometry):
    for index in range(geometry.GetPointCount()):
        require(all(math.isfinite(x) for x in geometry.GetPoint(index)),
                "geometry: nonfinite coordinate")
    for index in range(geometry.GetGeometryCount()):
        finite_geometry(geometry.GetGeometryRef(index))


def decode_geometry(hex_wkb, expected_type, ogr, label, bounds=None):
    try:
        raw = bytes.fromhex(hex_wkb)
        geometry = ogr.CreateGeometryFromWkb(raw)
        require(geometry is not None, "geometry: unreadable WKB")
        require(geometry.GetGeometryName() == expected_type.upper(),
                f"geometry: expected {expected_type}")
        require(geometry.GetCoordinateDimension() == 2 and not geometry.IsMeasured(),
                "geometry: expected 2D XY without Z or M")
        require(not geometry.IsEmpty(), "geometry: empty geometry")
        finite_geometry(geometry)
        require(geometry.IsValid(), "geometry: invalid topology")
        require(bytes(geometry.ExportToIsoWkb(ogr.wkbNDR)) == raw,
                "geometry: expected canonical little-endian ISO WKB without trailing bytes or SRID")
        if bounds is not None:
            west, east, south, north = geometry.GetEnvelope()
            require(bounds[0] <= west <= east <= bounds[1]
                    and bounds[2] <= south <= north <= bounds[3],
                    "geometry: coordinates outside the declared CRS area-of-use bounds")
        return geometry
    except (RuntimeError, TypeError, ValueError) as error:
        raise ValueError(f"{label} geometry: {error}") from error


def check_crs(reference, osr):
    result = {}
    for artifact in reference["crs_artifacts"]:
        code = artifact["epsg"]
        require(code in (7844, 9473) and code not in result, "CRS: unexpected or duplicate EPSG")
        raw = (ROOT / artifact["path"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == artifact["sha256"],
                f"CRS: EPSG:{code} hash mismatch")
        definition = json.loads(raw)
        require(definition["id"] == {"authority": "EPSG", "code": code},
                f"CRS: EPSG:{code} definition has a different authority code")
        parsed = osr.SpatialReference()
        parsed.SetFromUserInput(raw.decode())
        official = osr.SpatialReference()
        official.ImportFromEPSG(code)
        require(parsed.IsSame(official), f"CRS: EPSG:{code} definition differs from installed EPSG")
        result[code] = (parsed, definition)
    require(set(result) == {7844, 9473}, "CRS: both 7844 and 9473 are required")
    return result


def check_reference(reference, crs, ogr, osr):
    contract = reference["coordinate_contract"]
    require(contract["canonical_epsg"] == 7844 and contract["area_epsg"] == 9473,
            "CRS: expected canonical 7844 and area 9473")
    require(contract["geographic_tuple_order"] == ["longitude", "latitude"]
            and contract["projected_tuple_order"] == ["easting", "northing"],
            "coordinates: incorrect axis order contract")
    require(contract["dimensions"] == 2 and contract["geographic_unit"] == "degree"
            and contract["projected_unit"] == "metre" and contract["area_unit"] == "m2",
            "coordinates: incorrect dimensions or units")
    source, target = crs[7844][0].Clone(), crs[9473][0].Clone()
    for spatial_reference in (source, target):
        spatial_reference.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    forward = osr.CoordinateTransformation(source, target)
    inverse = osr.CoordinateTransformation(target, source)
    maximum_forward_error = maximum_inverse_error = 0.0
    require(reference["coordinate_cases"], "coordinates: no fixed cases")
    for case in reference["coordinate_cases"]:
        label = f"coordinates {case['case_id']}"
        require((case["source_epsg"], case["target_epsg"]) == (7844, 9473),
                f"{label}: CRS mislabelling")
        x, y = case["source_xy"]
        require(-180 <= finite(x, label) <= 180 and -90 <= finite(y, label) <= 90,
                f"{label}: source XY is outside longitude/latitude bounds")
        point = decode_geometry(case["source_wkb_hex"], "Point", ogr, label)
        require(list(point.GetPoint(0)[:2]) == [x, y], f"{label}: WKB and source XY differ")
        require(case["relative_tolerance"] == 0 and 0 < case["absolute_tolerance_m"] <= 0.001
                and 0 < case["inverse_absolute_tolerance_degree"] <= 1e-8,
                f"{label}: tolerance exceeds the fixed-reference contract")
        expected = case["expected_target_xy"]
        require(len(expected) == 2 and case["target_coordinate_unit"] == "metre",
                f"{label}: expected two target coordinates in metres")
        actual = forward.TransformPoint(x, y)[:2]
        # Invert the fixed expected coordinates, not the engine's forward result.
        restored = inverse.TransformPoint(*expected)[:2]
        for observed, wanted in zip(actual, expected):
            close(observed, wanted, case["absolute_tolerance_m"], label)
            maximum_forward_error = max(maximum_forward_error, abs(observed - wanted))
        for observed, wanted in zip(restored, (x, y)):
            close(observed, wanted, case["inverse_absolute_tolerance_degree"], label)
            maximum_inverse_error = max(maximum_inverse_error, abs(observed - wanted))
    require(reference["projected_area_cases"], "area: no fixed cases")
    for case in reference["projected_area_cases"]:
        label = f"area {case['case_id']}"
        require(case["epsg"] == 9473, f"{label}: CRS mislabelling")
        require(case["relative_tolerance"] == 0 and 0 < case["absolute_tolerance_m2"] <= 0.001,
                f"{label}: tolerance exceeds the fixed-reference contract")
        polygon = decode_geometry(case["wkb_hex"], "Polygon", ogr, label)
        close(polygon.GetArea(), case["expected_area_m2"], case["absolute_tolerance_m2"], label)
        close(case["width_m"] * case["height_m"], case["expected_area_m2"],
              case["absolute_tolerance_m2"], f"{label} exact rectangle")
    require({c["case_id"] for c in reference["allocation_cases"]}
            == {"complete_100", "fractional_101", "incomplete_100"},
            "allocation: complete, fractional and incomplete cases are required")
    for case in reference["allocation_cases"]:
        label = f"allocation {case['case_id']}"
        population = finite(case["source_population"], label)
        area = finite(case["source_area_m2"], label)
        require(population >= 0 and area > 0, f"{label}: invalid population or area")
        weights = [finite(a, label) / area for a in case["intersection_area_m2"]]
        require(len(weights) == len(case["expected_weights"])
                == len(case["expected_allocated_population"]), f"{label}: differing array lengths")
        require(all(0 <= w <= 1 for w in weights) and math.fsum(weights) <= 1,
                f"{label}: invalid support fractions")
        for weight, expected_weight, expected_population in zip(
            weights, case["expected_weights"], case["expected_allocated_population"]
        ):
            close(weight, expected_weight, case["weight_absolute_tolerance"], label)
            close(population * weight, expected_population, case["population_absolute_tolerance"], label)
        uncovered = 1 - math.fsum(weights)
        close(uncovered, case.get("expected_uncovered_weight", 0),
              case["weight_absolute_tolerance"], f"{label} uncovered weight")
        close(population * uncovered, case["expected_unallocated_population"],
              case["population_absolute_tolerance"], f"{label} residual population")
        close(math.fsum(case["expected_allocated_population"])
              + case["expected_unallocated_population"], population,
              case["population_absolute_tolerance"], f"{label} total population")
        require(not uncovered or case.get("renormalisation_allowed") is False,
                f"{label}: incomplete support must not be renormalised")
    return {"forward_max_absolute_error_m": maximum_forward_error,
            "inverse_max_absolute_error_degree": maximum_inverse_error}


def check_bundle(bundle, catalogue, crs, ogr):
    canonical = crs[7844][1]
    bbox = canonical["bbox"]
    bounds = (bbox["west_longitude"], bbox["east_longitude"],
              bbox["south_latitude"], bbox["north_latitude"])
    counts = {"spatial_tables": 0, "non_null_geometries": 0, "permitted_null_geometries": 0}
    for table_name, contract in catalogue["tables"].items():
        expected_type = contract["geometry_type"]
        if expected_type is None:
            continue
        table = bundle["tables"][table_name]
        metadata = table["geo"]
        column = metadata["columns"]["geometry"]
        require(metadata["version"] == "1.1.0" and metadata["primary_column"] == "geometry"
                and column["encoding"] == "WKB", f"bundle {table_name}: incorrect geo metadata")
        require(column["crs"] == canonical, f"bundle {table_name}: explicit CRS differs from checked EPSG:7844")
        require(column["geometry_types"] == [expected_type],
                f"bundle {table_name}: geometry type metadata differs from catalogue")
        counts["spatial_tables"] += 1
        for index, row in enumerate(table["rows"]):
            value = row["geometry"]
            if value is None:
                require(contract["nullable_geometry"],
                        f"bundle {table_name}[{index}]: geometry is not nullable")
                counts["permitted_null_geometries"] += 1
            else:
                decode_geometry(value, expected_type, ogr,
                                f"bundle {table_name}[{index}]", bounds)
                counts["non_null_geometries"] += 1
    require(counts["non_null_geometries"] > 0, "bundle: no geometry bytes were checked")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path,
                        default=ROOT / "fixtures/contracts/spatial-reference.json")
    parser.add_argument("--bundle", type=Path, default=ROOT / "fixtures/contracts/minimal.json")
    args = parser.parse_args()
    report = {"status": "failed", "errors": [], "scope": "dev_only_synthetic_fixture_checks",
              "production_runner_validation": "not_performed",
              "production_overlay_validation": "not_performed",
              "geoparquet_container_validation": "not_performed"}
    try:
        # Set before loading GDAL, and override PROJ's context setting explicitly.
        os.environ["PROJ_NETWORK"] = "OFF"
        from osgeo import gdal, ogr, osr
        gdal.UseExceptions()
        ogr.UseExceptions()
        osr.UseExceptions()
        osr.SetPROJEnableNetwork(False)
        gdal.PushErrorHandler("CPLQuietErrorHandler")
        report["runtime"] = {
            "python_executable": sys.executable, "gdal_version": gdal.VersionInfo("RELEASE_NAME"),
            "proj_version": ".".join(str(f()) for f in (
                osr.GetPROJVersionMajor, osr.GetPROJVersionMinor, osr.GetPROJVersionMicro)),
            "proj_network_enabled": bool(osr.GetPROJEnableNetwork()),
        }
        require(not report["runtime"]["proj_network_enabled"], "runtime: PROJ network remains enabled")
        reference = load_json(args.reference)
        crs = check_crs(reference, osr)
        report["coordinate_errors"] = check_reference(reference, crs, ogr, osr)
        report["counts"] = {"crs": len(crs), "coordinates": len(reference["coordinate_cases"]),
                            "projected_areas": len(reference["projected_area_cases"]),
                            "allocations": len(reference["allocation_cases"])}
        report["bundle_geometry_counts"] = check_bundle(
            load_json(args.bundle), load_json(ROOT / "contracts/0.1.0/catalogue.json"), crs, ogr)
        report["inputs"] = {str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in (args.reference, args.bundle, ROOT / "contracts/0.1.0/catalogue.json")}
        report["status"] = "passed"
    except ImportError as error:
        report["errors"].append(f"Dependency: run with system Python containing osgeo, e.g. /usr/bin/python3; {error}")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, AttributeError,
            IndexError, OverflowError) as error:
        report["errors"].append(str(error))
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
