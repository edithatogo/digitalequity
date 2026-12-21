# SPDX-License-Identifier: Apache-2.0
"""Compare *candidate* ED-directory codes with an incomplete facilities feed.

This never qualifies current ED operation, wait time, staffing or a whole-HHS
facility inventory. Callers must qualify the source-specific code crosswalk.
"""

import re


def _code(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{5}", value) is None:
        raise ValueError("facility code must be five-digit text")
    return value


def compare(directory_codes, feed_rows):
    """Retain exact code membership and source dates without inferring capacity."""
    codes = tuple(_code(code) for code in directory_codes)
    if not codes or len(set(codes)) != len(codes):
        raise ValueError("directory codes must be nonempty and unique")
    feed = {}
    for row in feed_rows:
        if not isinstance(row, dict):
            raise ValueError("feed row must be an object")
        code = _code(row.get("FacilityCode"))
        if code in feed:
            raise ValueError("duplicate facility code in feed")
        spaces = row.get("NumberOfTreatmentSpaces")
        if spaces is not None and (type(spaces) is not int or spaces < 0):
            raise ValueError("treatment spaces must be nonnegative integer or null")
        for field in ("TreatmentSpacesUpdatedDate", "DataUploadedTimestamp"):
            stamp = row.get(field)
            if stamp is not None and (not isinstance(stamp, str) or not stamp.strip()):
                raise ValueError(f"{field} must be text or null")
        feed[code] = row
    facilities = {}
    for code in codes:
        row = feed.get(code)
        facilities[code] = {
            "service_directory_listed": True,
            "wait_feed_row_present": row is not None,
            "reported_wait_minutes": None,
            "current_operation": None,
            "staffed_capacity": None,
            "reported_treatment_spaces": row.get("NumberOfTreatmentSpaces") if row else None,
            "treatment_spaces_updated_date": row.get("TreatmentSpacesUpdatedDate") if row else None,
            "data_uploaded_timestamp": row.get("DataUploadedTimestamp") if row else None,
        }
    return {"source_admitted": False, "release_authorised": False,
            "hhs_capacity": None, "facilities": facilities}
