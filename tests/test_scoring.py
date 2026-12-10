import sys
from datetime import date
from pathlib import Path

import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scoring as s

TODAY = date(2026, 12, 8)


def probs(extra=None):
    rows = [
        ["W1-01", 1, "mandatory", "x", "A", "", "Easy", 1, "2026-12-01", "yes", ""],
        ["W1-02", 1, "optional", "x", "B", "", "Medium", 2, "2026-12-01", "yes", ""],
        ["W1-03", 1, "optional", "x", "C", "", "Hard", 3, "2026-12-01", "yes", ""],
        ["W3-01", 3, "mandatory", "x", "Future", "", "Hard", 5, "2027-01-01", "yes", ""],
    ] + (extra or [])
    return pd.DataFrame(rows, columns=s.PROBLEM_COLS).astype(str)


def res(rows):
    return pd.DataFrame(rows, columns=s.RESULT_COLS)


def repos(users):
    return pd.DataFrame([[u.upper(), u, f"https://github.com/{u}/r", "", f"code-{u}"] for u in users], columns=s.REPO_COLS)


def run(problem_df, rows, users):
    p, _ = s.prepare_problems(problem_df, TODAY)
    board, solved, issues = s.compute(p, s.prepare_results(res(rows)), s.prepare_repos(repos(users)))
    return board.set_index("username"), issues


def r(u, pid, t="2026-12-02T10:00:00Z", flag="", seen="2026-12-08"):
    return [u, pid, f"{pid}.cpp", t, "", seen, flag]


def test_points_and_rank():
    b, _ = run(probs(), [r("a", "W1-01"), r("a", "W1-03"), r("b", "W1-02")], ["a", "b"])
    assert b.loc["a", "points"] == 4 and b.loc["a", "rank"] == 1
    assert b.loc["b", "points"] == 2 and b.loc["b", "rank"] == 2


def test_tiebreak_earlier_wins_and_identical_share_rank():
    rows = [r("a", "W1-02", "2026-12-03T10:00:00Z"), r("b", "W1-02", "2026-12-02T10:00:00Z"),
            r("c", "W1-02", "2026-12-02T10:00:00Z")]
    b, _ = run(probs(), rows, ["a", "b", "c"])
    assert b.loc["b", "rank"] == 1 and b.loc["c", "rank"] == 1 and b.loc["a", "rank"] == 3


def test_duplicates_count_once():
    b, _ = run(probs(), [r("a", "W1-02"), r("a", "w1-02", "2026-12-04T10:00:00Z")], ["a"])
    assert b.loc["a", "points"] == 2 and b.loc["a", "solved"] == 1


def test_unknown_ids_ignored_and_reported():
    b, issues = run(probs(), [r("a", "W9-99"), r("a", "W1-01")], ["a"])
    assert b.loc["a", "points"] == 1 and any("W9-99" in i for i in issues)


def test_future_flag_uses_first_seen():
    p, _ = s.prepare_problems(probs(), TODAY)
    out = s.prepare_results(res([r("a", "W1-01", "2027-03-01T00:00:00Z", "FUTURE", "2026-12-08")]))
    assert str(out.loc[0, "effective_time"].date()) == "2026-12-08"


def test_retired_problem_keeps_points_but_leaves_list():
    p = probs().copy()
    p.loc[p["id"] == "W1-03", "active"] = "no"
    pp, _ = s.prepare_problems(p, TODAY)
    assert not pp.set_index("id").loc["W1-03", "visible"]
    board, _, _ = s.compute(pp, s.prepare_results(res([r("a", "W1-03")])), s.prepare_repos(repos(["a"])))
    assert board.set_index("username").loc["a", "points"] == 3


def test_future_week_hidden_and_mandatory_total():
    p, _ = s.prepare_problems(probs(), TODAY)
    assert not p.set_index("id").loc["W3-01", "visible"]
    b, _ = run(probs(), [r("a", "W1-01")], ["a"])
    assert b.loc["a", "mandatory_total"] == 1 and b.loc["a", "mandatory_done"] == 1


def test_everyone_listed_even_with_no_results_and_empty_inputs():
    b, _ = run(probs(), [r("a", "W1-01")], ["a", "z"])
    assert b.loc["z", "points"] == 0 and b.loc["z", "rank"] == 2
    p, _ = s.prepare_problems(pd.DataFrame(), TODAY)
    board, _, _ = s.compute(p, s.prepare_results(pd.DataFrame()), s.prepare_repos(pd.DataFrame()))
    assert board.empty


def test_codename_lookup_is_case_insensitive_and_exact():
    rp = s.prepare_repos(repos(["a", "b"]))
    assert s.find_by_codename(rp, "  CODE-A ") == "a"
    assert s.find_by_codename(rp, "code-") is None
    assert s.find_by_codename(rp, "") is None


def test_shared_or_missing_codename_matches_nobody_and_is_reported():
    df = repos(["a", "b", "c"])
    df.loc[df["github_username"] == "a", "codename"] = "same-code"
    df.loc[df["github_username"] == "b", "codename"] = "SAME-code"
    df.loc[df["github_username"] == "c", "codename"] = ""
    rp = s.prepare_repos(df)
    assert s.find_by_codename(rp, "same-code") is None
    p, _ = s.prepare_problems(probs(), TODAY)
    _, _, issues = s.compute(p, s.prepare_results(res([])), rp)
    assert any("sharing a codename" in i and "'a'" in i for i in issues)
    assert any("no codename" in i and "'c'" in i for i in issues)


def test_visible_from_accepts_iso_and_day_first_dates():
    out = s.parse_dates(pd.Series(["2026-12-15", "05/01/2027", "", "garbage"]))
    assert out.iloc[0].date() == date(2026, 12, 15)
    assert out.iloc[1].date() == date(2027, 1, 5)      # 5 January, not 1 May
    assert pd.isna(out.iloc[2]) and pd.isna(out.iloc[3])


def test_sheet_error_values_are_not_treated_as_mentees():
    df = repos(["a", "b"])
    df.loc[len(df)] = ["#REF!", "#REF!", "#REF!", "", "#REF!"]
    df.loc[len(df)] = ["", "", "", "", ""]
    rp = s.prepare_repos(df)
    assert sorted(rp["github_username"]) == ["a", "b"]


def test_unreadable_visible_from_stays_hidden_and_is_reported():
    extra = [["W9-01", 9, "optional", "x", "Odd", "", "Easy", 1, "soon-ish", "yes", ""]]
    p, issues = s.prepare_problems(probs(extra), TODAY)
    row = p.set_index("id").loc["W9-01"]
    assert not row["visible"] and row["active"]
    assert any("W9-01" in i and "unreadable" in i for i in issues)


def test_future_dated_active_week_is_locked_not_missing():
    p, _ = s.prepare_problems(probs(), TODAY)
    w3 = p.set_index("id").loc["W3-01"]
    assert w3["active"] and not w3["visible"] and str(w3["visible_from"]) == "2027-01-01"
