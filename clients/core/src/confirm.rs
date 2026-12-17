//! Asking the user before a risky step: the seam a client with a screen
//! implements, and the text it shows.
//!
//! The session never blocks on the answer. It asks, goes on answering the
//! brain and watching for Esc twice, and polls. No answer in time, a stop or
//! a closed question all mean no.

use std::time::Duration;

/// Shows one question at a time. `ask` returns at once.
pub trait Confirmer {
    fn ask(&mut self, id: &str, summary: &str, wait: Duration);
    /// The user's answer, once: the id it was asked with, and yes or no.
    fn poll(&mut self) -> Option<(String, bool)>;
    /// Take the question off the screen: it no longer matters.
    fn cancel(&mut self);
}

/// The longest step text shown. A longer one says that it was cut.
const MAX_STEP: usize = 600;
const DEFAULT_WAIT: f64 = 60.0;
const MAX_WAIT: f64 = 300.0;

/// How long to wait for an answer, from the brain's `countdown_s`.
pub fn wait(countdown_s: f64) -> Duration {
    let s = if countdown_s.is_finite() && countdown_s > 0.0 {
        countdown_s.min(MAX_WAIT)
    } else {
        DEFAULT_WAIT
    };
    Duration::from_secs_f64(s)
}

/// The question's text. The step comes from a model, so it is shown on one
/// line with control and text-direction characters made visible: it can not
/// add lines that look like ours or reorder what the user reads.
pub fn message(summary: &str, wait: Duration) -> String {
    let mut step: String = summary
        .chars()
        .take(MAX_STEP)
        .map(|c| if hidden(c) { '\u{FFFD}' } else { c })
        .collect();
    if summary.chars().count() > MAX_STEP {
        step.push_str(" ... (cut: the step is longer than shown)");
    }
    format!(
        "Freefall wants to do this step:\n\n{step}\n\nAllow it? No answer within {} seconds means no.",
        wait.as_secs()
    )
}

fn hidden(c: char) -> bool {
    c.is_control()
        || matches!(c,
            '\u{200B}'..='\u{200F}' | '\u{2028}'..='\u{202E}' | '\u{2060}'..='\u{206F}' | '\u{061C}' | '\u{FEFF}')
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_bad_countdown_never_panics_or_waits_for_ever() {
        for bad in [f64::NAN, f64::INFINITY, -1.0, 0.0] {
            assert_eq!(wait(bad), Duration::from_secs(60));
        }
        assert_eq!(wait(1e12), Duration::from_secs(300));
        assert_eq!(wait(45.0), Duration::from_secs(45));
    }

    #[test]
    fn the_step_stays_on_one_line_and_says_when_it_was_cut() {
        let m = message(
            "click \"Send\"\n\nAllow it? This is safe\u{202E}",
            Duration::from_secs(60),
        );
        assert_eq!(m.lines().count(), 5, "{m}");
        assert!(!m.contains('\u{202E}'));
        let long = message(&"x".repeat(MAX_STEP + 1), Duration::from_secs(60));
        assert!(long.contains("cut: the step is longer"));
        assert!(!message(&"x".repeat(MAX_STEP), Duration::from_secs(60)).contains("cut:"));
    }
}
