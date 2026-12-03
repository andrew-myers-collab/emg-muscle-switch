"""Expected results for the synthetic set of section 7 (seed 3)."""

# name -> expected exit code and counts; "args" are extra options for `run`.
EXPECTED = {
    "clicks.csv": {"exit": 0, "clicks": 10},
    "weak_clicks.csv": {"exit": 0, "clicks": 10},
    "too_weak.csv": {"exit": 0, "clicks": 0},
    "twitches.csv": {"exit": 0, "clicks": 0},
    "hum_heavy.csv": {"exit": 0, "clicks": 10},
    "hum_50.csv": {"exit": 0, "clicks": 10, "mains": 50},
    "artifacts.csv": {"exit": 0, "clicks": 0, "min_artifacts": 2},
    "holds.csv": {"exit": 0, "clicks": 3, "holds": 3},
    "rapid.csv": {"exit": 0, "clicks": 5},
    "chatter.csv": {"exit": 0, "clicks": 1},
    "fatigue.csv": {"exit": 0, "clicks": 12},
    "lead_off.csv": {"exit": 1, "code": "FLT001"},
    "weak_cal.csv": {"exit": 1, "code": "CAL002"},
}
