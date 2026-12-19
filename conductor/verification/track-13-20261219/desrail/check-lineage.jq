# SPDX-License-Identifier: Apache-2.0
# Pass the four independently hash-checked JSON snapshots in the documented order.
def check($ok):
  if $ok == true then . else error("DesRail version evidence differs") end;

def edition($record; $registry; $id; $issued):
  ("10.5281/zenodo." + ($id | tostring)) as $doi
  | check($record.id == $id and $record.conceptrecid == "23308675")
  | check($record.doi == $doi and $registry.doi == $doi)
  | check($record.metadata.title == $registry.titles[0].title)
  | check($record.metadata.publication_date == $issued)
  | check([$registry.dates[] | select(.dateType == "Issued") | .date] == [$issued])
  | check([$registry.relatedIdentifiers[] | select(.relationType == "IsVersionOf")
           | .relatedIdentifier] == ["10.5281/zenodo.23308675"])
  | check($record.metadata.access_right == "open" and $record.metadata.license.id == "cc-by-4.0")
  | check([$registry.rightsList[].rightsIdentifier] == ["cc-by-4.0"])
  | check(($record.files | length) == ([$record.files[].key] | unique | length))
  | check(all($record.files[]; (.checksum | test("^md5:[0-9a-f]{32}$"))
              and (.size | type) == "number" and .size > 0 and (.size | floor) == .size))
  | [$record.files[] | select(.key | endswith(".zip")) | {key, size, checksum}] | sort_by(.key);

check(length == 4)
| edition(.[0]; .[1].data.attributes; 23308676; "2026-10-12") as $early
| edition(.[2]; .[3].data.attributes; 23967385; "2026-11-05") as $late
| check(.[0].metadata.title == .[2].metadata.title)
| check(($early | length) == 8 and ($late | length) == 9)
| check(($early - $late) == [])
| check([($late - $early)[].key] == ["desrail-simpat-2026-11_scripts.zip"])
| [$early[].key | select(contains("raw_capture_"))] as $captures
| [$early[].key | select(contains("gtfs_static_snapshot"))] as $schedules
| check($captures == ["desrail-simpat-2026-10_raw_capture_20260908.zip",
                      "desrail-simpat-2026-10_raw_capture_20260909.zip",
                      "desrail-simpat-2026-10_raw_capture_20260910.zip"])
| check($schedules == ["desrail-simpat-2026-10_gtfs_static_snapshot.zip"])
| {
    deposit_families: 1,
    matching_archive_descriptors: ($early | length),
    shared_raw_capture_descriptors: ($captures | length),
    shared_schedule_descriptors: ($schedules | length),
    verified_journey_count: null
  }
