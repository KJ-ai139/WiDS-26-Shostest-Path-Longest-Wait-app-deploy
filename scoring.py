"""Pure scoring logic for the leaderboard. No Streamlit imports, so it is easy to test.

Rules (see README):
- Every listed problem a mentee has a file for counts once, worth its points.
- Retired (inactive) problems keep their points for people who already solved them.
- No weekly cap: the fixed problem pool is the cap.
- Rank by points (high first), then by the time the mentee's latest counted file was
  committed (earlier first). Identical (points, time) share a rank.
- A result flagged FUTURE (commit time later than the script run) uses first_seen instead.
"""
from __future__ import annotations

import pandas as pd

PROBLEM_COLS = ["id", "week", "type", "platform", "problem", "link", "tier",
                "points", "visible_from", "active", "notes"]
RESULT_COLS = ["mentee", "problem_id", "filename", "commit_time_utc",
               "commit_url", "first_seen", "flag"]
REPO_COLS = ["name", "github_username", "repo_url", "submitted_at", "codename"]

NO_VALUES = {"no", "n", "false", "0", "f"}


def _ensure(df: pd.DataFrame | None, cols: list[str]) -> pd.DataFrame:
    """Lower-case headers, add any missing columns, keep only the expected ones."""
    df = pd.DataFrame() if df is None else df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols].fillna("")


def parse_dates(series: pd.Series) -> pd.Series:
    """ISO dates (2026-12-15) first; anything else is read day-first (15/12/2026).

    Google Sheets shows dates in the sheet's locale, so a typed date can come out of the
    published CSV as 15/12/2026. Reading those day-first avoids silently swapping day and month.
    """
    text = series.astype(str).str.strip()
    iso = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    rest = text.where(iso.isna() & (text != ""))
    other = pd.to_datetime(rest, format="mixed", dayfirst=True, errors="coerce")
    return iso.fillna(other)


def prepare_problems(df, today) -> tuple[pd.DataFrame, list[str]]:
    issues: list[str] = []
    df = _ensure(df, PROBLEM_COLS)
    df["id"] = df["id"].astype(str).str.strip().str.upper()
    df = df[df["id"] != ""]
    dupes = df[df["id"].duplicated()]["id"].tolist()
    if dupes:
        issues.append(f"Duplicate problem IDs in Problems tab (first one used): {sorted(set(dupes))}")
    df = df.drop_duplicates("id", keep="first").copy()

    df["week"] = pd.to_numeric(df["week"], errors="coerce")
    bad_week = df[df["week"].isna()]["id"].tolist()
    if bad_week:
        issues.append(f"Problems with a missing or invalid week (hidden): {bad_week}")
    df = df[df["week"].notna()].copy()

    df["points"] = pd.to_numeric(df["points"], errors="coerce").fillna(0)
    df["type"] = df["type"].astype(str).str.strip().str.lower()
    df["tier"] = df["tier"].astype(str).str.strip().str.title()
    df["active"] = ~df["active"].astype(str).str.strip().str.lower().isin(NO_VALUES)
    raw = df["visible_from"].astype(str).str.strip()
    parsed = parse_dates(df["visible_from"])
    vf = parsed.dt.date
    # a date that is typed but unreadable must NOT open the week early: keep it hidden and say so
    bad = (raw != "") & parsed.isna()
    if bad.any():
        issues.append(f"Problems with an unreadable visible_from (kept hidden until fixed): {sorted(df.loc[bad, 'id'])}")
    df["visible_from"] = vf
    df["visible"] = df["active"] & ~bad & vf.apply(lambda d: bool(pd.isna(d)) or d <= today)
    return df.sort_values(["week", "id"]).reset_index(drop=True), issues


def prepare_results(df) -> pd.DataFrame:
    df = _ensure(df, RESULT_COLS)
    df["mentee"] = df["mentee"].astype(str).str.strip().str.lower()
    df["problem_id"] = df["problem_id"].astype(str).str.strip().str.upper()
    df = df[(df["mentee"] != "") & (df["problem_id"] != "")].copy()
    commit = pd.to_datetime(df["commit_time_utc"], errors="coerce", utc=True)
    seen = pd.to_datetime(df["first_seen"], errors="coerce", utc=True)
    flag = df["flag"].astype(str).str.strip().str.upper()
    use_commit = commit.notna() & (flag != "FUTURE")
    df["effective_time"] = commit.where(use_commit, seen)
    df["first_seen"] = seen
    df["flag"] = flag
    # one row per (mentee, problem): keep the earliest
    df = df.sort_values("effective_time", na_position="last")
    df = df.drop_duplicates(["mentee", "problem_id"], keep="first")
    return df.reset_index(drop=True)


def prepare_repos(df) -> pd.DataFrame:
    df = _ensure(df, REPO_COLS)
    df["github_username"] = df["github_username"].astype(str).str.strip().str.lower()
    df["name"] = df["name"].astype(str).str.strip()
    # GitHub names are letters, digits and hyphens; this also drops sheet errors such as #REF!
    df = df[df["github_username"].str.fullmatch(r"[a-z0-9][a-z0-9-]*")]
    # latest submission per username wins
    df = df.drop_duplicates("github_username", keep="last").reset_index(drop=True)
    df["codename"] = df["codename"].astype(str).str.strip()
    df["codename_key"] = df["codename"].str.lower()
    has = df["codename_key"] != ""
    # a codename two mentees share cannot identify anyone, so it matches nobody
    df["codename_dupe"] = has & df["codename_key"].duplicated(keep=False)
    return df


def find_by_codename(repos: pd.DataFrame, text: str) -> str | None:
    """GitHub username for a typed codename, or None if empty, unknown or shared."""
    key = str(text or "").strip().lower()
    if not key or repos.empty:
        return None
    hit = repos[(repos["codename_key"] == key) & (~repos["codename_dupe"])]
    return hit.iloc[0]["github_username"] if len(hit) == 1 else None


def compute(problems: pd.DataFrame, results: pd.DataFrame, repos: pd.DataFrame):
    """Return (board, solved, issues).

    board:  one row per mentee with rank, name, points, solved, mandatory_done, reached
    solved: results joined to problems (only IDs that exist in the Problems tab)
    issues: list of human-readable data problems for the admin view
    """
    issues: list[str] = []
    known = results["problem_id"].isin(problems["id"])
    unknown = sorted(set(results.loc[~known, "problem_id"]))
    if unknown:
        issues.append(f"Results rows with IDs not in the Problems tab (ignored): {unknown}")
    future = sorted(set(results.loc[results["flag"] == "FUTURE", "mentee"]))
    if future:
        issues.append(f"Commit time later than the script run (first_seen used instead): {future}")

    solved = results[known].merge(
        problems[["id", "points", "type", "week", "visible"]],
        left_on="problem_id", right_on="id", how="left")

    mand_ids = set(problems.loc[(problems["type"] == "mandatory") & problems["visible"], "id"])
    solved["is_mandatory"] = solved["problem_id"].isin(mand_ids)

    agg = solved.groupby("mentee").agg(
        points=("points", "sum"),
        solved=("problem_id", "count"),
        mandatory_done=("is_mandatory", "sum"),
        reached=("effective_time", "max"),
    )

    names = dict(zip(repos["github_username"], repos["name"]))
    everyone = list(dict.fromkeys(list(repos["github_username"]) + list(agg.index)))
    not_in_repos = sorted(set(agg.index) - set(repos["github_username"]))
    if not_in_repos:
        issues.append(f"Mentees in Results but not in the Repos tab: {not_in_repos}")
    no_code = sorted(repos.loc[repos["codename_key"] == "", "github_username"])
    if no_code:
        issues.append(f"Mentees with no codename (they cannot log in): {no_code}")
    dupe_code = sorted(repos.loc[repos["codename_dupe"], "github_username"])
    if dupe_code:
        issues.append(f"Mentees sharing a codename (none of them can log in): {dupe_code}")
    no_results = sorted(set(repos["github_username"]) - set(agg.index))
    if no_results:
        issues.append(f"Mentees with a repo but no results yet: {no_results}")

    board = agg.reindex(everyone)
    board["points"] = board["points"].fillna(0)
    board["solved"] = board["solved"].fillna(0).astype(int)
    board["mandatory_done"] = board["mandatory_done"].fillna(0).astype(int)
    board.index.name = "username"
    board = board.reset_index()
    board["name"] = board["username"].map(names).fillna(board["username"])
    board = board.sort_values(["points", "reached", "name"],
                              ascending=[False, True, True], na_position="last").reset_index(drop=True)

    ranks, prev, r = [], object(), 0
    for i, (p, t) in enumerate(zip(board["points"], board["reached"])):
        key = (p, None if pd.isna(t) else t)
        if key != prev:
            r, prev = i + 1, key
        ranks.append(r)
    board.insert(0, "rank", ranks)
    board["mandatory_total"] = len(mand_ids)
    return board, solved, issues
