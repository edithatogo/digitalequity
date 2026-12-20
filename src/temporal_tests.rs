//! Compatibility vectors captured with the pre-migration Chrono 0.4.46 dependency.
//! The reference crate is kept outside this repository and its dependency graph.
use super::*;

#[test]
fn rfc3339_retains_offsets_precision_and_leap_markers() {
    let accepted = [
        (
            "1970-01-01T00:00:00Z",
            0,
            0,
            "1970-01-01",
            0,
            "+00:00",
            "1970-01-01T00:00:00Z",
            "1970-01-01T00:00:00Z",
        ),
        (
            "1969-12-31T23:59:59.999Z",
            -1,
            -1,
            "1969-12-31",
            0,
            "+00:00",
            "1969-12-31T23:59:59Z",
            "1969-12-31T23:59:59.999Z",
        ),
        (
            "2026-12-20T02:03:04.100Z",
            1797732184,
            1797732184100,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04.100Z",
        ),
        (
            "2026-12-20T02:03:04.123400Z",
            1797732184,
            1797732184123,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04.123400Z",
        ),
        (
            "2026-12-20T02:03:04.123456789123Z",
            1797732184,
            1797732184123,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04.123456789Z",
        ),
        (
            "2026-12-20t02:03:04z",
            1797732184,
            1797732184000,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04Z",
        ),
        (
            "2026-12-20 02:03:04Z",
            1797732184,
            1797732184000,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04Z",
        ),
        (
            "2026-12-20T02:03:04+10:00",
            1797696184,
            1797696184000,
            "2026-12-20",
            36000,
            "+10:00",
            "2026-12-19T16:03:04Z",
            "2026-12-19T16:03:04Z",
        ),
        (
            "2026-12-20T02:03:04-03:30",
            1797744784,
            1797744784000,
            "2026-12-20",
            -12600,
            "-03:30",
            "2026-12-20T05:33:04Z",
            "2026-12-20T05:33:04Z",
        ),
        (
            "2026-12-20T02:03:04−03:30",
            1797744784,
            1797744784000,
            "2026-12-20",
            -12600,
            "-03:30",
            "2026-12-20T05:33:04Z",
            "2026-12-20T05:33:04Z",
        ),
        (
            "2026-12-20T02:03:04-00:00",
            1797732184,
            1797732184000,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04Z",
        ),
        (
            "2026-12-20T02:03:04+23:59",
            1797645844,
            1797645844000,
            "2026-12-20",
            86340,
            "+23:59",
            "2026-12-19T02:04:04Z",
            "2026-12-19T02:04:04Z",
        ),
        (
            "2026-12-20T02:03:04.0000000000001Z",
            1797732184,
            1797732184000,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:04Z",
            "2026-12-20T02:03:04Z",
        ),
        (
            "2016-12-31T23:59:60Z",
            1483228799,
            1483228800000,
            "2016-12-31",
            0,
            "+00:00",
            "2016-12-31T23:59:60Z",
            "2016-12-31T23:59:60Z",
        ),
        (
            "2016-12-31T23:59:60.5Z",
            1483228799,
            1483228800500,
            "2016-12-31",
            0,
            "+00:00",
            "2016-12-31T23:59:60Z",
            "2016-12-31T23:59:60.500Z",
        ),
        (
            "2017-01-01T09:59:60.5+10:00",
            1483228799,
            1483228800500,
            "2017-01-01",
            36000,
            "+10:00",
            "2016-12-31T23:59:60Z",
            "2016-12-31T23:59:60.500Z",
        ),
        (
            "2026-12-20T02:03:60.123456789123Z",
            1797732239,
            1797732240123,
            "2026-12-20",
            0,
            "+00:00",
            "2026-12-20T02:03:60Z",
            "2026-12-20T02:03:60.123456789Z",
        ),
        (
            "2024-02-29T00:00:00Z",
            1709164800,
            1709164800000,
            "2024-02-29",
            0,
            "+00:00",
            "2024-02-29T00:00:00Z",
            "2024-02-29T00:00:00Z",
        ),
        (
            "0000-01-01T00:00:00+23:59",
            -62167305540,
            -62167305540000,
            "0000-01-01",
            86340,
            "+23:59",
            "-0001-12-31T00:01:00Z",
            "-0001-12-31T00:01:00Z",
        ),
        (
            "9999-12-31T23:59:59-23:59",
            253402387139,
            253402387139000,
            "9999-12-31",
            -86340,
            "-23:59",
            "+10000-01-01T23:58:59Z",
            "+10000-01-01T23:58:59Z",
        ),
    ];
    for (input, seconds, millis, date, offset, offset_text, utc_seconds, utc_auto) in accepted {
        let actual = Instant::parse(input).unwrap();
        assert_eq!(actual.timestamp(), seconds, "{input}");
        assert_eq!(actual.timestamp_millis(), millis, "{input}");
        assert_eq!(actual.local_date().to_string(), date, "{input}");
        assert_eq!(actual.offset_seconds(), offset, "{input}");
        assert_eq!(actual.offset_text(), offset_text, "{input}");
        assert_eq!(actual.utc_seconds(), utc_seconds, "{input}");
        assert_eq!(actual.utc_auto(), utc_auto, "{input}");
    }
}

#[test]
fn rejected_timestamp_forms_stay_rejected() {
    for input in [
        "2026-12-20T02:03:04.Z",
        "2026-12-20_02:03:04Z",
        "2026-12-20\t02:03:04Z",
        "2026-12-20T02:03:04+24:00",
        "2026-12-20T02:03:04+01:60",
        "2026-12-20T02:03:04+1000",
        "2026-12-20T02:03:04+10:00:00",
        "2026-12-20T02:03:04+10",
        "2026-12-20T02:03:04",
        "2026-12-20T02:03:04Z ",
        " 2026-12-20T02:03:04Z",
        "2026-12-20T02:03:04,5Z",
        "2016-12-31T23:59:61Z",
        "2026-02-29T00:00:00Z",
        "2026-12-20T24:00:00Z",
        "+10000-01-01T00:00:00Z",
        "2026-1-01T00:00:00Z",
        "2026-01-01T1:00:00Z",
        "2026-12-20T02:03:04Z[Australia/Brisbane]",
        "2026-12-20T02:03:04Z[UTC]",
        "2026-12-20T02:03:04+00:00[UTC]",
        "2026-12-20T02:03:04Z\n",
    ] {
        assert!(Instant::parse(input).is_err(), "{input}");
    }
}

#[test]
fn date_grammar_bounds_and_gregorian_days_are_unchanged() {
    let accepted = [
        ("2024-02-29", "2024-02-29", Some("2024-03-01")),
        ("2000-02-29", "2000-02-29", Some("2000-03-01")),
        ("0000-02-29", "0000-02-29", Some("0000-03-01")),
        ("2026-1-2", "2026-01-02", Some("2026-01-03")),
        ("2026-01-2", "2026-01-02", Some("2026-01-03")),
        ("1-1-1", "0001-01-01", Some("0001-01-02")),
        ("2026- 1- 2", "2026-01-02", Some("2026-01-03")),
        (" 2026-01-02", "2026-01-02", Some("2026-01-03")),
        ("+2026-01-02", "2026-01-02", Some("2026-01-03")),
        ("+00002026-01-02", "2026-01-02", Some("2026-01-03")),
        ("+10000-01-01", "+10000-01-01", Some("+10000-01-02")),
        ("-0001-01-01", "-0001-01-01", Some("-0001-01-02")),
        ("-262143-01-01", "-262143-01-01", Some("-262143-01-02")),
        ("+262142-12-31", "+262142-12-31", None),
        (" 2026-01-02", "2026-01-02", Some("2026-01-03")),
    ];
    for (input, canonical, next) in accepted {
        let actual = parse_date(input).unwrap();
        assert_eq!(actual.to_string(), canonical, "{input}");
        assert_eq!(
            next_date(actual).map(|d| d.to_string()),
            next.map(str::to_owned),
            "{input}"
        );
    }
    for input in [
        "2023-02-29",
        "1900-02-29",
        "2026 -01-02",
        "2026-01-02 ",
        "2026-01-02T00:00:00Z",
        "2026-+1-2",
        "10000-01-01",
        "-262144-01-01",
        "+262143-01-01",
        "2026-0-0",
        "2026-001-01",
    ] {
        assert!(parse_date(input).is_err(), "{input}");
    }
    assert!(date_from_ymd(MIN_YEAR - 1, 1, 1).is_none());
    assert!(date_from_ymd(MAX_YEAR + 1, 1, 1).is_none());
    assert!(date_from_ymd(2026, 257, 1).is_none());
    assert!(date_from_ymd(2026, 1, 257).is_none());
}

#[test]
fn naive_upload_times_never_acquire_a_timezone() {
    for (input, accepted) in [
        ("2026-12-20T02:03:04", true),
        ("2026-12-20T02:03:04.123456789123", true),
        ("2026-12-20T02:03:60.5", true),
        ("2026-1-2T2:3:4", true),
        ("2026-12-20t02:03:04", false),
        ("2026-12-20 02:03:04", false),
        ("2026-12-20T02:03:04Z", false),
        ("2026-12-20T02:03:04+00:00", false),
        ("2026-12-20T02:03:04.", false),
        ("2026-12-20T02:03:04. 5", false),
        ("2026-12-20T 2: 3: 4", true),
        ("2026-12-20T02:03:04 ", false),
        ("+262142-12-31T23:59:60.5", true),
        ("-262143-01-01T00:00:00", true),
    ] {
        assert_eq!(validate_naive_datetime(input).is_ok(), accepted, "{input}");
    }
}

#[test]
fn completion_months_keep_the_publishers_abbreviation_grammar() {
    for (input, canonical) in [
        ("Jan, 2026", Some("2026-01-01")),
        ("jan,2026", Some("2026-01-01")),
        ("JAN, 2026", Some("2026-01-01")),
        ("January, 2026", None),
        ("Jan , 2026", None),
        (" Jan, 2026", Some("2026-01-01")),
        ("Jan,2026 ", None),
        ("Jan,1", Some("0001-01-01")),
        ("Jan,+10000", Some("+10000-01-01")),
        ("jan, 2026", Some("2026-01-01")),
        ("Foo, 2026", None),
    ] {
        assert_eq!(
            completion_month(input).ok().map(|d| d.to_string()),
            canonical.map(str::to_owned),
            "{input}"
        );
    }
}

#[test]
fn millisecond_epochs_keep_their_range_and_fraction_groups() {
    for (input, expected) in [
        (-9223372036854775808_i64, None),
        (-8334601228800001_i64, None),
        (-8334601228800000_i64, Some("-262143-01-01T00:00:00Z")),
        (-1_i64, Some("1969-12-31T23:59:59.999Z")),
        (0_i64, Some("1970-01-01T00:00:00Z")),
        (1_i64, Some("1970-01-01T00:00:00.001Z")),
        (100_i64, Some("1970-01-01T00:00:00.100Z")),
        (1234567890123_i64, Some("2009-02-13T23:31:30.123Z")),
        (8210266876799999_i64, Some("+262142-12-31T23:59:59.999Z")),
        (8210266876800000_i64, None),
        (9223372036854775807_i64, None),
    ] {
        let actual = Instant::from_millis(input);
        assert_eq!(
            actual.map(Instant::utc_auto),
            expected.map(str::to_owned),
            "{input}"
        );
        if let Some(actual) = actual {
            assert_eq!(actual.timestamp_millis(), input);
        }
    }
}

#[test]
fn leap_ordering_and_legacy_elapsed_time_are_separate_contracts() {
    let values = [
        "2016-12-31T23:59:59.4Z",
        "2016-12-31T23:59:60Z",
        "2016-12-31T23:59:60.5Z",
        "2017-01-01T00:00:00Z",
        "2017-01-01T01:00:00Z",
        "2016-12-31T23:58:60.1Z",
        "2017-01-01T09:59:60.5+10:00",
    ];
    let expected = [
        [
            (Ordering::Equal, 0_i128),
            (Ordering::Less, -600000000_i128),
            (Ordering::Less, -1100000000_i128),
            (Ordering::Less, -600000000_i128),
            (Ordering::Less, -3600600000000_i128),
            (Ordering::Greater, 60300000000_i128),
            (Ordering::Less, -1100000000_i128),
        ],
        [
            (Ordering::Greater, 600000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Less, -500000000_i128),
            (Ordering::Less, 0_i128),
            (Ordering::Less, -3600000000000_i128),
            (Ordering::Greater, 60900000000_i128),
            (Ordering::Less, -500000000_i128),
        ],
        [
            (Ordering::Greater, 1100000000_i128),
            (Ordering::Greater, 500000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Less, 500000000_i128),
            (Ordering::Less, -3599500000000_i128),
            (Ordering::Greater, 61400000000_i128),
            (Ordering::Equal, 0_i128),
        ],
        [
            (Ordering::Greater, 600000000_i128),
            (Ordering::Greater, 0_i128),
            (Ordering::Greater, -500000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Less, -3600000000000_i128),
            (Ordering::Greater, 59900000000_i128),
            (Ordering::Greater, -500000000_i128),
        ],
        [
            (Ordering::Greater, 3600600000000_i128),
            (Ordering::Greater, 3600000000000_i128),
            (Ordering::Greater, 3599500000000_i128),
            (Ordering::Greater, 3600000000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Greater, 3659900000000_i128),
            (Ordering::Greater, 3599500000000_i128),
        ],
        [
            (Ordering::Less, -60300000000_i128),
            (Ordering::Less, -60900000000_i128),
            (Ordering::Less, -61400000000_i128),
            (Ordering::Less, -59900000000_i128),
            (Ordering::Less, -3659900000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Less, -61400000000_i128),
        ],
        [
            (Ordering::Greater, 1100000000_i128),
            (Ordering::Greater, 500000000_i128),
            (Ordering::Equal, 0_i128),
            (Ordering::Less, 500000000_i128),
            (Ordering::Less, -3599500000000_i128),
            (Ordering::Greater, 61400000000_i128),
            (Ordering::Equal, 0_i128),
        ],
    ];
    for (i, left) in values.iter().enumerate() {
        for (j, right) in values.iter().enumerate() {
            let a = Instant::parse(left).unwrap();
            let b = Instant::parse(right).unwrap();
            assert_eq!(a.cmp(&b), expected[i][j].0, "{left} versus {right}");
            assert_eq!(
                (a - b).whole_nanoseconds(),
                expected[i][j].1,
                "{left} minus {right}"
            );
        }
    }
    let leap = Instant::parse("2016-12-31T23:59:60.5Z").unwrap();
    let midnight = Instant::parse("2017-01-01T00:00:00Z").unwrap();
    assert!(midnight > leap);
    assert!(std::time::Duration::try_from(midnight - leap).is_err());
    assert_eq!(
        std::time::Duration::try_from(leap - midnight)
            .unwrap()
            .as_nanos(),
        500_000_000
    );
}

#[test]
fn next_day_keeps_utc_calendar_boundaries_and_leap_behavior() {
    for (input, expected) in [
        ("2016-12-31T23:59:59.4Z", "2017-01-01T23:59:59.400Z"),
        ("2016-12-31T23:59:60Z", "2017-01-01T23:59:59Z"),
        ("2016-12-31T23:59:60.5Z", "2017-01-01T23:59:59.500Z"),
        ("2017-01-01T00:00:00Z", "2017-01-02T00:00:00Z"),
        ("2017-01-01T01:00:00Z", "2017-01-02T01:00:00Z"),
        ("2016-12-31T23:58:60.1Z", "2017-01-01T23:58:59.100Z"),
        ("2017-01-01T09:59:60.5+10:00", "2017-01-01T23:59:59.500Z"),
    ] {
        assert_eq!(
            Instant::parse(input)
                .unwrap()
                .next_day()
                .unwrap()
                .utc_auto(),
            expected
        );
    }
    for (start, end) in [
        ("2024-02-28", "2024-02-29"),
        ("2024-02-29", "2024-03-01"),
        ("1900-02-28", "1900-03-01"),
        ("2026-12-31", "2027-01-01"),
    ] {
        let start = Instant::midnight(parse_date(start).unwrap());
        let end = Instant::midnight(parse_date(end).unwrap());
        assert_eq!(start.next_day(), Some(end));
        assert_eq!((end - start).whole_days(), 1);
    }
    assert!(
        Instant::midnight(parse_date("+262142-12-31").unwrap())
            .next_day()
            .is_none()
    );
}
