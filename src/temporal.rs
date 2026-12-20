//! The project's existing date and timestamp contracts, backed by `time`.
//!
//! The four input forms used by the adapters retain their original grammar.
//! Leap-second markers remain distinct: neither flattening them nor applying a
//! new leap-second table would preserve the previously admitted evidence.
use anyhow::{Context as _, Result, ensure};
use std::{cmp::Ordering, ops::Sub};
use time::{
    Month, OffsetDateTime, SignedDuration, Time, UtcOffset, format_description::well_known::Rfc3339,
};

pub(crate) use time::Date;

const MIN_YEAR: i32 = -262_143;
const MAX_YEAR: i32 = 262_142;

fn supported_year(year: i32) -> bool {
    (MIN_YEAR..=MAX_YEAR).contains(&year)
}

pub(crate) fn date_from_ymd(year: i32, month: u32, day: u32) -> Option<Date> {
    if !supported_year(year) {
        return None;
    }
    Date::from_calendar_date(
        year,
        Month::try_from(u8::try_from(month).ok()?).ok()?,
        day.try_into().ok()?,
    )
    .ok()
}

// Numeric fields in the existing strptime forms allow leading whitespace and
// one or two digits. An explicit year sign permits more than four digits.
fn number(input: &mut &str, width: usize, signed: bool) -> Result<i32> {
    *input = input.trim_start();
    let negative = signed && input.starts_with('-');
    let has_sign = signed && (negative || input.starts_with('+'));
    if has_sign {
        *input = &input[1..];
    }
    let digits = input.bytes().take_while(u8::is_ascii_digit).count();
    let length = digits.min(if has_sign { usize::MAX } else { width });
    ensure!(length > 0, "missing numeric date or time component");
    let value: i32 = input[..length].parse()?;
    *input = &input[length..];
    Ok(if negative { -value } else { value })
}

fn literal(input: &mut &str, expected: char) -> Result<()> {
    *input = input
        .strip_prefix(expected)
        .context("invalid date or time separator")?;
    Ok(())
}

fn date_prefix(input: &mut &str) -> Result<Date> {
    let year = number(input, 4, true)?;
    literal(input, '-')?;
    let month = number(input, 2, false)?;
    literal(input, '-')?;
    let day = number(input, 2, false)?;
    date_from_ymd(year, month as u32, day as u32).context("invalid calendar date")
}

pub(crate) fn parse_date(mut input: &str) -> Result<Date> {
    let date = date_prefix(&mut input)?;
    ensure!(input.is_empty(), "trailing date input");
    Ok(date)
}

pub(crate) fn next_date(date: Date) -> Option<Date> {
    date.next_day().filter(|next| supported_year(next.year()))
}

pub(crate) fn completion_month(mut input: &str) -> Result<Date> {
    input = input.trim_start();
    let label = input.get(..3).context("invalid abbreviated month")?;
    let month = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]
    .iter()
    .position(|name| name.eq_ignore_ascii_case(label))
    .context("invalid abbreviated month")?;
    input = &input[3..];
    literal(&mut input, ',')?;
    let year = number(&mut input, 4, true)?;
    ensure!(input.is_empty(), "trailing completion month input");
    date_from_ymd(year, month as u32 + 1, 1).context("invalid completion month")
}

pub(crate) fn validate_naive_datetime(mut input: &str) -> Result<()> {
    date_prefix(&mut input)?;
    literal(&mut input, 'T')?;
    let hour = number(&mut input, 2, false)?;
    literal(&mut input, ':')?;
    let minute = number(&mut input, 2, false)?;
    literal(&mut input, ':')?;
    let second = number(&mut input, 2, false)?;
    if let Some(fraction) = input.strip_prefix('.') {
        let digits = fraction.bytes().take_while(u8::is_ascii_digit).count();
        ensure!(digits > 0, "missing fractional seconds");
        input = &fraction[digits..];
    }
    ensure!(
        input.is_empty(),
        "naive timestamp has an offset or trailing input"
    );
    ensure!(second <= 60, "invalid second");
    // This form is only validated, never converted to an instant. A :60 marker
    // is admitted exactly as before, without asserting that a leap occurred.
    Time::from_hms(
        hour.try_into()?,
        minute.try_into()?,
        second.min(59).try_into()?,
    )?;
    Ok(())
}

#[derive(Clone, Copy, Debug)]
pub(crate) struct Instant {
    base: OffsetDateTime,
    leap: bool,
}

impl Instant {
    pub(crate) fn parse(value: &str) -> Result<Self> {
        ensure!(
            value.get(..19).is_some_and(str::is_ascii),
            "invalid RFC3339 date and time"
        );
        ensure!(
            matches!(value.as_bytes().get(10), Some(b'T' | b't' | b' ')),
            "invalid RFC3339 separator"
        );
        let leap = value.get(17..19) == Some("60");
        // The former parser accepts U+2212 as an offset minus sign. Time's RFC
        // parser accepts more separators and flattens leap seconds; guard the
        // former and retain the latter separately instead of changing evidence.
        let mut normalized = value.replace('−', "-");
        if leap {
            normalized.replace_range(17..19, "59");
        }
        let base = OffsetDateTime::parse(&normalized, &Rfc3339)?;
        Ok(Self { base, leap })
    }

    pub(crate) fn from_millis(value: i64) -> Option<Self> {
        let base = OffsetDateTime::from_unix_timestamp_nanos(i128::from(value) * 1_000_000).ok()?;
        supported_year(base.year()).then_some(Self { base, leap: false })
    }

    pub(crate) fn midnight(date: Date) -> Self {
        Self {
            base: OffsetDateTime::new_in_offset(date, Time::MIDNIGHT, UtcOffset::UTC),
            leap: false,
        }
    }

    pub(crate) fn now() -> Self {
        let base = OffsetDateTime::now_utc();
        assert!(
            supported_year(base.year()),
            "current time outside the supported calendar"
        );
        Self { base, leap: false }
    }

    pub(crate) fn to_utc(self) -> Self {
        Self {
            base: self.base.to_offset(UtcOffset::UTC),
            ..self
        }
    }

    pub(crate) fn local_date(self) -> Date {
        self.base.date()
    }

    pub(crate) fn timestamp(self) -> i64 {
        self.base.unix_timestamp()
    }

    pub(crate) fn timestamp_millis(self) -> i64 {
        self.timestamp() * 1_000 + i64::from(self.subsecond() / 1_000_000)
    }

    fn subsecond(self) -> u32 {
        self.base.nanosecond() + u32::from(self.leap) * 1_000_000_000
    }

    pub(crate) fn offset_seconds(self) -> i32 {
        self.base.offset().whole_seconds()
    }

    pub(crate) fn offset_text(self) -> String {
        let offset = self.offset_seconds();
        format!(
            "{}{:02}:{:02}",
            if offset < 0 { '-' } else { '+' },
            offset.abs() / 3600,
            offset.abs() % 3600 / 60
        )
    }

    pub(crate) fn next_day(self) -> Option<Self> {
        let base = self.base.checked_add(SignedDuration::days(1))?;
        supported_year(base.to_offset(UtcOffset::UTC).year()).then_some(Self { base, leap: false })
    }

    fn utc_text(self, fractional: bool) -> String {
        let time = self.to_utc().base;
        let mut text = format!(
            "{}T{:02}:{:02}:{:02}",
            time.date(),
            time.hour(),
            time.minute(),
            time.second() + u8::from(self.leap)
        );
        let nano = time.nanosecond();
        if fractional && nano != 0 {
            if nano.is_multiple_of(1_000_000) {
                text.push_str(&format!(".{:03}", nano / 1_000_000));
            } else if nano.is_multiple_of(1_000) {
                text.push_str(&format!(".{:06}", nano / 1_000));
            } else {
                text.push_str(&format!(".{nano:09}"));
            }
        }
        text.push('Z');
        text
    }

    pub(crate) fn utc_seconds(self) -> String {
        self.utc_text(false)
    }

    pub(crate) fn utc_auto(self) -> String {
        self.utc_text(true)
    }
}

impl PartialEq for Instant {
    fn eq(&self, other: &Self) -> bool {
        self.cmp(other) == Ordering::Equal
    }
}
impl Eq for Instant {}
impl PartialOrd for Instant {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}
impl Ord for Instant {
    fn cmp(&self, other: &Self) -> Ordering {
        (self.timestamp(), self.subsecond()).cmp(&(other.timestamp(), other.subsecond()))
    }
}
impl Sub for Instant {
    type Output = SignedDuration;

    fn sub(self, rhs: Self) -> Self::Output {
        let mut seconds = self.timestamp() - rhs.timestamp();
        // Preserve the old wall-clock leap-marker convention, including its
        // cross-midnight behavior. This is not a new astronomical time scale.
        match self
            .timestamp()
            .rem_euclid(86_400)
            .cmp(&rhs.timestamp().rem_euclid(86_400))
        {
            Ordering::Greater if rhs.leap => seconds += 1,
            Ordering::Less if self.leap => seconds -= 1,
            _ => {}
        }
        SignedDuration::nanoseconds_i128(
            i128::from(seconds) * 1_000_000_000 + i128::from(self.subsecond())
                - i128::from(rhs.subsecond()),
        )
    }
}

#[cfg(test)]
#[path = "temporal_tests.rs"]
mod tests;
