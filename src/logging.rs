//! Structured Rust logging backed by `tracing`, written exclusively to stderr.
//!
//! Stdout is reserved for machine-readable JSON command output.

use clap::ValueEnum;
use tracing_subscriber::EnvFilter;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, ValueEnum)]
pub enum LogFormat {
    #[default]
    Text,
    Json,
}

/// Initialise the global `tracing` subscriber targeting `std::io::stderr`.
///
/// Precedence: explicit `level` argument > `DHE_LOG` > `RUST_LOG` > `warn`.
/// Repeated calls are safely ignored via `try_init()`.
pub fn init(level: Option<&str>, format: LogFormat) {
    let filter = level
        .map(EnvFilter::new)
        .or_else(|| EnvFilter::try_from_env("DHE_LOG").ok())
        .or_else(|| EnvFilter::try_from_env("RUST_LOG").ok())
        .unwrap_or_else(|| EnvFilter::new("warn"));

    match format {
        LogFormat::Text => {
            let _ = tracing_subscriber::fmt()
                .with_env_filter(filter)
                .with_writer(std::io::stderr)
                .with_target(true)
                .try_init();
        }
        LogFormat::Json => {
            let _ = tracing_subscriber::fmt()
                .json()
                .with_env_filter(filter)
                .with_writer(std::io::stderr)
                .with_target(true)
                .try_init();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::ValueEnum;

    #[test]
    fn log_format_variants_and_try_init_are_safe() {
        assert_eq!(LogFormat::from_str("text", true).unwrap(), LogFormat::Text);
        assert_eq!(LogFormat::from_str("json", true).unwrap(), LogFormat::Json);
        init(Some("warn"), LogFormat::Json);
        // Repeated init must be a harmless no-op.
        init(Some("info"), LogFormat::Text);
    }
}
