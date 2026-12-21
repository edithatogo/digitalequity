# SPDX-License-Identifier: Apache-2.0
"""Replay the original FNQROC map attachment offline; never assign service/exposure.

Only a compact, descriptive source-integrity receipt is printed. The original
KMZ and any row-level derivative must remain outside public Git and CI.
"""

import argparse
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat
import sys
import xml.etree.ElementTree as ET
import zipfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.edition_bytes import read_edition

KML_NS = 'http://www.opengis.net/kml/2.2'
K = '{' + KML_NS + '}'
KMZ_SHA = '5c22101029698e0bdf0fe2fc38530c2d2a7e5323b1b4340d216de1b69897fc90'
KML_SHA = '9000095cff04ce8e7a8e51bed005772c38f386d94e10fc221205d908ea3f9691'
KMZ_BYTES = 1_051_528
KML_BYTES = 3_197_679
GROUPS = {
    'Final_Driven.kmz': 54,
    'Final_SS Second 3G Black Spots.kmz': 503,
    'Final_SS Second 4G Black Spots.kmz': 281,
    'Towns & Points': 17,
    'FNQROC_MBSP Sites.kmz': 32,
    'Local Govt boundaries.kmz': 11,
    'Time Series Test Locns': 33,
    'Network Performance Test Locns': 323,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _location(value):
    require(value is not None, 'point coordinates absent')
    words = value.strip().split()
    require(len(words) == 1, 'point needs one coordinate tuple')
    parts = words[0].split(',')
    require(len(parts) in (2, 3) and all(parts), 'point coordinate count differs')
    try:
        numbers = tuple(float(s) for s in parts)
    except ValueError as exc:
        raise ValueError('invalid point coordinates') from exc
    require(all(map(math.isfinite, numbers)) and -180 <= numbers[0] <= 180
            and -90 <= numbers[1] <= 90, 'nonfinite or out-of-bounds point')
    return numbers


def _placemarks(root):
    """Return each placemark once with only its explicitly nested group labels."""
    stack = [(root, ())]
    while stack:
        element, groups = stack.pop()
        if element.tag in (K+'Document', K+'Folder'):
            name = element.findtext(K+'name')
            groups += ((name,) if name is not None else ())
        if element.tag == K+'Placemark':
            yield groups, element
        stack.extend((child, groups) for child in reversed(element))


def inspect_edition(raw, *, expected_sha256, expected_kml_sha256, expected_groups,
                    max_kml_bytes=8*1024*1024):
    """Check archive, edition, KML structure and aggregates without source output.

    Caller-supplied expected hashes/groups permit small synthetic fixture tests;
    production CLI uses the pinned original edition constants exclusively.
    """
    require(isinstance(raw, bytes) and 0 < len(raw) <= 8*1024*1024,
            'source ZIP needs bounded nonempty bytes')
    require(isinstance(expected_sha256, str) and
            re.fullmatch(r'[0-9a-f]{64}', expected_sha256) is not None and
            hashlib.sha256(raw).hexdigest() == expected_sha256,
            'KMZ source edition differs')
    require(isinstance(expected_groups, dict) and bool(expected_groups) and
            all(isinstance(k, str) and k and type(v) is int and v > 0
                for k, v in expected_groups.items()), 'expected groups are invalid')
    require(type(max_kml_bytes) is int and 0 < max_kml_bytes <= 8*1024*1024,
            'KML byte bound is invalid')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            require(len(infos) == 1 and infos[0].filename == 'doc.kml',
                    'archive members differ or are duplicated')
            member = infos[0]
            require(member.file_size <= max_kml_bytes and member.file_size > 0 and
                    member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) and
                    not member.flag_bits & 1 and not stat.S_ISLNK(member.external_attr >> 16),
                    'unsafe or oversized KML archive entry')
            with archive.open(member, 'r') as stream:
                document = stream.read(max_kml_bytes + 1)
            require(len(document) == member.file_size, 'incomplete KML content')
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise ValueError('invalid KMZ container') from exc
    require(isinstance(expected_kml_sha256, str) and
            re.fullmatch(r'[0-9a-f]{64}', expected_kml_sha256) is not None and
            hashlib.sha256(document).hexdigest() == expected_kml_sha256,
            'KML inner edition differs')
    require(not re.search(rb'<!\s*(?:DOCTYPE|ENTITY)\b', document, re.I),
            'KML DTD and entities are not admitted')
    try:
        root = ET.fromstring(document)
    except ET.ParseError as exc:
        raise ValueError('invalid KML document') from exc
    require(root.tag == K+'kml', 'unknown KML namespace')
    require(not any(e.tag == K+'NetworkLink' for e in root.iter()),
            'network-linked KML requires independent source review')
    counts = Counter()
    result = {g: {'placemarks':0, 'point_geometries':0, 'unique_point_locations':0,
                  'native_placemark_ids':0, 'native_timestamp_elements':0}
              for g in expected_groups}
    locations = {g: set() for g in expected_groups}
    for path, node in _placemarks(root):
        group = [g for g in path if g in expected_groups]
        require(len(group) == 1, 'missing or ambiguous map group')
        name = group[0]
        result[name]['placemarks'] += 1
        result[name]['native_placemark_ids'] += bool(node.get('id'))
        result[name]['native_timestamp_elements'] += sum(
            e.tag in (K+'TimeStamp', K+'TimeSpan') for e in node.iter())
        point = node.find(K+'Point')
        if point is not None:
            value = _location(point.findtext(K+'coordinates'))
            locations[name].add(value)
            result[name]['point_geometries'] += 1
    require({name: data['placemarks'] for name,data in result.items()} == expected_groups,
            'map group membership or count differs')
    for name, coords in locations.items():
        result[name]['unique_point_locations'] = len(coords)
    counts.update(e.tag for e in root.iter())
    return {
        'format': 'fnqroc_original_kmz_review_v1',
        'source_sha256': expected_sha256,
        'kml_sha256': expected_kml_sha256,
        'source_bytes': len(raw),
        'kml_bytes': len(document),
        'total_placemarks': sum(d['placemarks'] for d in result.values()),
        'groups': dict(sorted(result.items())),
        'native_timestamp_elements': counts[K+'TimeStamp'] + counts[K+'TimeSpan'],
        'network_links': counts[K+'NetworkLink'],
        'external_links_followed': 0,
        'source_use_status': 'unreviewed',
        'serving_asset_crosswalk': None,
        'first_service_intervals': 0,
        'eligible_untreated_controls': 0,
        'analytical_admission': False,
        'scope': 'descriptive_source_structure_only',
    }


def replay_file(path, *, byte_count=KMZ_BYTES, expected_sha256=KMZ_SHA,
                expected_kml_sha256=KML_SHA, expected_groups=None):
    location = Path(path).resolve()
    require(not location.is_relative_to(Path(__file__).resolve().parents[1]),
            'original-source bytes must remain outside the checkout')
    raw = read_edition(Path(path), byte_count, expected_sha256)
    return inspect_edition(raw, expected_sha256=expected_sha256,
                           expected_kml_sha256=expected_kml_sha256,
                           expected_groups=GROUPS if expected_groups is None else expected_groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--offline', action='store_true', required=True)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(replay_file(args.source), indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
