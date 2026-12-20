# SPDX-License-Identifier: Apache-2.0
# Secondary cross-check for this release only. Pass 4G then 5G, ascending floors.
def nested($a; $b):
    all(range(0; 101); . as $i | $a.ping_ms_fine[$i].results >= $b.ping_ms_fine[$i].results);
def agrees:
    . as $h
    | (.ping_ms_fine | length) == 101 and (.ping_ms | length) == 11
      and (.ping_ms[10].lower_bound == 300 and .ping_ms[10].upper_bound == null)
      and (.ping_ms[10].results > 0)
      and all(.ping_ms[]; . as $bin
          | $bin.results == ([$h.ping_ms_fine[]
              | select(.lower_bound >= $bin.lower_bound and
                       ($bin.upper_bound == null or .lower_bound < $bin.upper_bound))
              | .results] | add));
. as $documents
| length == 8
  and all(.[]; agrees)
  and (unique_by(.ping_ms_fine) | length == 5)
  and all(0, 1, 2, 4, 5, 6; . as $i | nested($documents[$i]; $documents[$i+1]))
