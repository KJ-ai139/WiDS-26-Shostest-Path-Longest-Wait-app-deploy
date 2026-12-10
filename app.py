"""Shortest Path, Longest Wait: problems, leaderboard and rules (read-only).

Data comes from published Google Sheet tabs (CSV links). With no links configured
the app runs on the sample files in data/ so you can try it locally.
"""
import html
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import scoring

ROOT = Path(__file__).parent
KEYS = ["problems", "results", "repos", "settings"]
DEFAULT_SETTINGS = {
    "leaderboard_top_n": "10",
    "show_full_leaderboard": "no",
    "template_repo_url": "",
    "resources_url": "",
    "credits": "",
    "announcement": "",
    "bg_dim": "0.55",
}

st.set_page_config(page_title="Shortest Path, Longest Wait", page_icon="🧭", layout="wide")

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=Inter:wght@400;500;600&display=swap');
@property --n { syntax: '<integer>'; initial-value: 0; inherits: false; }
@keyframes rise { from { opacity: 0; transform: translateY(16px); } to { opacity: 1; transform: none; } }
@keyframes draw { to { stroke-dashoffset: 0; } }
@keyframes pop { 0% { transform: scale(0); opacity: 0; } 70% { transform: scale(1.35); } 100% { transform: scale(1); opacity: 1; } }
@keyframes glow { 0%, 100% { box-shadow: 0 0 22px rgba(240,207,122,.16); } 50% { box-shadow: 0 0 42px rgba(240,207,122,.40); } }
@keyframes count { from { --n: 0; } }
.block-container { max-width: 1400px; padding: 4.5rem 2rem 3rem 2rem; }
footer { visibility: hidden; }
h2, h3 { font-family: 'Bricolage Grotesque', 'Inter', sans-serif; letter-spacing: -0.01em; }
[data-testid="stMetricValue"] { color: #f0cf7a; font-family: 'Bricolage Grotesque', 'Inter', sans-serif; }
div[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stExpander"] {
  background: rgba(14, 22, 46, .70); backdrop-filter: blur(6px); border-radius: 14px; }
.rise { animation: rise .7s cubic-bezier(.2,.7,.2,1) var(--d, 0s) backwards; }
.cnt { --n: var(--v); counter-reset: n var(--n); animation: count 1.4s ease-out var(--d, .2s) backwards; }
.cnt::after { content: counter(n); }
.logo path { stroke-dasharray: 140; stroke-dashoffset: 140; animation: draw 1.8s ease-out .3s forwards; }
.logo circle { transform-box: fill-box; transform-origin: center;
               animation: pop .5s ease-out calc(.3s + var(--i) * .24s) backwards; }
.wl-head { display: flex; align-items: center; gap: 22px; flex-wrap: wrap; margin-bottom: 6px; }
.wl-title { font-family: 'Bricolage Grotesque', 'Inter', sans-serif; font-weight: 800; line-height: 1.02;
            font-size: clamp(34px, 6vw, 66px); letter-spacing: -0.03em; margin: 0; color: #f4f6fb; }
.wl-title span { color: #f0cf7a; text-shadow: 0 0 28px rgba(240,207,122,.28); }
.wl-sub { font-family: 'Inter', sans-serif; color: #a9b8d6; font-size: 16px; margin: 8px 0 0 0; }
.wl-kicker { font-family: 'Inter', sans-serif; color: #7fe0d4; font-size: 12px; font-weight: 600;
             letter-spacing: .18em; text-transform: uppercase; margin-bottom: 8px; }
.wl-stats { display: flex; gap: 14px; flex-wrap: wrap; margin: 18px 0 20px 0; }
.wl-stat { background: rgba(18,27,54,.78); border: 1px solid #223055; border-radius: 14px; padding: 12px 20px; min-width: 150px; }
.wl-stat b { display: block; font-family: 'Bricolage Grotesque', 'Inter', sans-serif; font-size: 30px; color: #f0cf7a; }
.wl-stat span { font-family: 'Inter', sans-serif; font-size: 13px; color: #a9b8d6; }
.wl-announce { background: rgba(240,207,122,.09); border: 1px dashed rgba(240,207,122,.55); color: #f6e3a8;
               border-radius: 12px; padding: 10px 16px; margin: 0 0 16px 0; font-family: 'Inter', sans-serif; font-size: 15px; }
.wl-card { background: linear-gradient(160deg, rgba(22,34,71,.92) 0%, rgba(15,24,48,.92) 100%); border: 1px solid #223055;
           border-radius: 18px; padding: 20px 22px; height: 100%; box-sizing: border-box;
           transition: transform .25s ease, border-color .25s ease; }
.wl-card:hover { transform: translateY(-5px); border-color: #3a4f88; }
.wl-card.first { border-color: #f0cf7a; animation: rise .8s cubic-bezier(.2,.7,.2,1) var(--d, 0s) backwards, glow 3.6s ease-in-out 1.4s infinite; }
.wl-card.me { outline: 2px solid #7fe0d4; }
.wl-badge { display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px;
            border-radius: 50%; color: #0b1226; font-family: 'Bricolage Grotesque', 'Inter', sans-serif; font-weight: 800; margin-bottom: 10px; }
.wl-name { font-family: 'Bricolage Grotesque', 'Inter', sans-serif; font-size: 21px; font-weight: 700; color: #e8edf7; overflow-wrap: anywhere; }
.wl-you { font-size: 11px; font-weight: 600; letter-spacing: .1em; color: #7fe0d4; margin-left: 8px; }
.wl-pts { font-family: 'Bricolage Grotesque', 'Inter', sans-serif; font-size: 44px; font-weight: 800; color: #f0cf7a; line-height: 1.1; margin-top: 6px; }
.wl-pts i { font-style: normal; }
.wl-pts span { font-size: 15px; color: #a9b8d6; font-weight: 500; font-family: 'Inter', sans-serif; }
.wl-meta { font-family: 'Inter', sans-serif; font-size: 13px; color: #a9b8d6; margin-top: 4px; }
.wl-lock { background: rgba(15,24,48,.7); border: 1px dashed #2a3a66; border-radius: 14px; padding: 14px 20px; margin: 8px 0;
           color: #8d9dc2; font-family: 'Inter', sans-serif; }
.wl-lock b { color: #b3c0dc; font-family: 'Bricolage Grotesque', 'Inter', sans-serif; }
.wl-credits { text-align: center; color: #8d9dc2; font-family: 'Inter', sans-serif; font-size: 14px; padding: 26px 0 6px 0; }
@media (prefers-reduced-motion: reduce) {
  .rise, .cnt, .logo circle, .wl-card, .wl-card.first { animation: none !important; transition: none !important; }
  .logo path { animation: none !important; stroke-dashoffset: 0 !important; }
}
</style>
"""

NET_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="360" viewBox="0 0 560 360">'
    '<g stroke="rgba(127,224,212,0.09)" stroke-width="1" fill="none">'
    '<path d="M40 60 L180 30 L300 110 L430 50 L520 150 M40 60 L110 170 L250 230 L300 110 M250 230 L390 250 L520 150 '
    'M390 250 L500 310 M110 170 L60 300 L200 330 L250 230"/></g>'
    '<g fill="rgba(240,207,122,0.14)"><circle cx="40" cy="60" r="2.6"/><circle cx="180" cy="30" r="2.6"/>'
    '<circle cx="300" cy="110" r="2.6"/><circle cx="430" cy="50" r="2.6"/><circle cx="520" cy="150" r="2.6"/>'
    '<circle cx="110" cy="170" r="2.6"/><circle cx="250" cy="230" r="2.6"/><circle cx="390" cy="250" r="2.6"/>'
    '<circle cx="500" cy="310" r="2.6"/><circle cx="60" cy="300" r="2.6"/><circle cx="200" cy="330" r="2.6"/></g></svg>'
)


def background_css(dim: float) -> str:
    """Page background. Drop a file named background.jpg/.png/.webp into static/ to use your own image."""
    base = "linear-gradient(180deg, #0b1226 0%, #0d1633 55%, #0a1022 100%)"
    custom = next((n for n in ("background.jpg", "background.jpeg", "background.png", "background.webp")
                   if (ROOT / "static" / n).exists()), None)
    if custom:
        shade = f"linear-gradient(rgba(11,18,38,{dim}), rgba(11,18,38,{dim}))"
        layers = f'{shade}, url("app/static/{custom}") center / cover no-repeat, {base}'
    else:
        glow = ("radial-gradient(900px 520px at 6% -8%, rgba(127,224,212,.16), transparent 62%), "
                "radial-gradient(800px 500px at 104% 0%, rgba(240,207,122,.13), transparent 58%)")
        pattern = f'url("data:image/svg+xml;utf8,{quote(NET_SVG)}") 0 0 / 560px 360px repeat'
        layers = f"{glow}, {pattern}, {base}"
    return (f"<style>.stApp {{ background: {layers}; background-attachment: fixed; }}"
            "[data-testid='stHeader'] { background: transparent; }</style>")


LOGO = (
    '<svg class="logo" width="68" height="68" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<path d="M10 40 L20 14 L44 8 L58 28 L48 54 L24 56 Z" fill="none" stroke="#7fe0d4" stroke-width="2.5" '
    'stroke-linejoin="round"/>'
    '<g fill="#f0cf7a"><circle style="--i:0" cx="10" cy="40" r="5"/><circle style="--i:1" cx="20" cy="14" r="3.5"/>'
    '<circle style="--i:2" cx="44" cy="8" r="3.5"/><circle style="--i:3" cx="58" cy="28" r="3.5"/>'
    '<circle style="--i:4" cx="48" cy="54" r="3.5"/><circle style="--i:5" cx="24" cy="56" r="3.5"/></g></svg>'
)
TIER_CSS = {
    "Easy": "background-color:#0f3a39;color:#7fe0d4",
    "Medium": "background-color:#3d3417;color:#f0cf7a",
    "Hard": "background-color:#4a2420;color:#ffb4a2",
}
BADGE = {1: "#f0cf7a", 2: "#c9d3e6", 3: "#d9a07a"}


# ---------------------------------------------------------------- data loading
def source_url(key: str) -> str | None:
    try:
        url = st.secrets.get("urls", {}).get(key)
    except Exception:
        url = None
    return url or os.environ.get(f"WIDS_{key.upper()}_URL") or None


@st.cache_data(ttl=60, show_spinner=False)
def read_csv(key: str, url: str | None) -> pd.DataFrame:
    src = url if url else str(ROOT / "data" / f"sample_{key}.csv")
    return pd.read_csv(src, dtype=str, keep_default_na=False)


REQUIRED = {"problems": ["id", "week", "points"], "results": ["mentee", "problem_id"],
            "repos": ["github_username", "codename"]}
PERSONAL = ("email", "roll")


def check_schema(key: str, df: pd.DataFrame) -> str | None:
    """Reject a sheet that is the wrong tab, or that contains personal data."""
    cols = [str(c).strip().lower() for c in df.columns]
    personal = [c for c in cols if any(p in c for p in PERSONAL)]
    if personal:
        return (f"The {key} link points at a sheet with personal columns ({', '.join(personal)}). "
                "It looks like the form responses tab. Stop publishing that tab and publish the "
                "tracker's own tab instead. This sheet was ignored.")
    missing = [c for c in REQUIRED.get(key, []) if c not in cols]
    if missing:
        return (f"The {key} sheet is missing the column(s) {', '.join(missing)}. "
                "Check that the link points at the right tab. This sheet was ignored.")
    return None


URLS = {k: source_url(k) for k in KEYS}
LIVE = any(URLS.values())  # sample data only when NO link is set; never a mix


def load(key: str):
    """Return (table, error message or None)."""
    if not LIVE:
        return read_csv(key, None), None
    url = URLS[key]
    if url is None:
        msg = None if key == "settings" else f"The {key} link is not set in the app secrets."
        return pd.DataFrame(), msg
    try:
        df = read_csv(key, url)
    except Exception as exc:  # network error, bad link, sheet not published
        return pd.DataFrame(), f"Could not load the {key} sheet ({type(exc).__name__})."
    problem = check_schema(key, df)
    return (pd.DataFrame(), problem) if problem else (df, None)


tables, errors = {}, []
for k in KEYS:
    tables[k], err = load(k)
    if err:
        errors.append(err)

today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
problems, p_issues = scoring.prepare_problems(tables["problems"], today)
results = scoring.prepare_results(tables["results"])
repos = scoring.prepare_repos(tables["repos"])
board, solved, c_issues = scoring.compute(problems, results, repos)

settings = dict(DEFAULT_SETTINGS)
if not tables["settings"].empty:
    s = tables["settings"].copy()
    s.columns = [c.strip().lower() for c in s.columns]
    if {"key", "value"} <= set(s.columns):
        settings.update({str(k).strip(): str(v).strip() for k, v in zip(s["key"], s["value"])})
try:
    top_n = max(1, int(float(settings["leaderboard_top_n"])))
except ValueError:
    top_n = 10
show_full = settings["show_full_leaderboard"].lower() in {"yes", "y", "true", "1"}
try:
    bg_dim = min(0.95, max(0.0, float(settings["bg_dim"])))
except ValueError:
    bg_dim = 0.55
st.markdown(STYLE + background_css(bg_dim), unsafe_allow_html=True)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def week_label(w: float) -> str:
    return "Week 2.5 (buffer)" if abs(w - 2.5) < 1e-9 else f"Week {w:g}"


vis = problems[problems["visible"]]

# ---------------------------------------------------------------------- header
def counter(n: int) -> str:
    return f'<b class="cnt" style="--v:{n}" aria-label="{n}"></b>'


st.markdown(
    f'<div class="wl-head rise">{LOGO}<div><div class="wl-kicker">WiDS 6.0 &nbsp;·&nbsp; Mentor project</div>'
    '<h1 class="wl-title">Shortest Path, <span>Longest Wait</span></h1>'
    '<p class="wl-sub">From graph algorithms to the Travelling Salesman Problem</p></div></div>'
    f'<div class="wl-stats"><div class="wl-stat rise" style="--d:.15s">{counter(len(repos))}<span>mentees</span></div>'
    f'<div class="wl-stat rise" style="--d:.25s">{counter(len(vis))}<span>problems open</span></div>'
    f'<div class="wl-stat rise" style="--d:.35s">{counter(len(solved))}<span>solutions found</span></div></div>',
    unsafe_allow_html=True,
)
if settings["announcement"]:
    st.markdown(f'<div class="wl-announce rise">{html.escape(settings["announcement"])}</div>', unsafe_allow_html=True)

if not LIVE:
    st.warning("Showing sample data. Set the sheet links in the app secrets to go live. "
               "Try the codename `sample-03`.")
for e in errors:
    st.error(e)

# -------------------------------------------------------------------- codename
with st.container(border=True):
    left, right = st.columns([1, 2], vertical_alignment="center")
    code = left.text_input("Your codename", type="password", key="codename",
                           placeholder="the codename you chose in the form",
                           help="Enter it to see which of your solutions were found. "
                                "Only you can see this view.")
    me_user = scoring.find_by_codename(repos, code)
    me = board[board["username"] == me_user].iloc[0] if me_user else None
    my_solved = (solved[solved["mentee"] == me_user].set_index("problem_id")
                 if me is not None else pd.DataFrame())
    if me is not None:
        right.markdown(f"**Hi, {html.escape(str(me['name']))}.** Your row is highlighted below.")
        c1, c2, c3, c4 = right.columns(4)
        c1.metric("Rank", int(me["rank"]))
        c2.metric("Points", f"{me['points']:g}")
        c3.metric("Mandatory", f"{int(me['mandatory_done'])}/{int(me['mandatory_total'])}")
        c4.metric("Solved", f"{int(me['solved'])}/{len(vis)}")
    elif code.strip():
        right.error("No match. Use the codename you entered in the Google Form.")
    else:
        right.caption("Enter your codename to see which of your solutions were found and "
                      "what to fix. You choose it when you submit your repo in the Google Form.")

tab_problems, tab_board, tab_rules = st.tabs(["Problems", "Leaderboard", "Rules"])

# -------------------------------------------------------------------- problems
with tab_problems:
    if vis.empty:
        st.info("No problems are open yet. Check back when the first week starts.")
    latest = vis["week"].max() if not vis.empty else None
    for wk, grp in vis.groupby("week"):
        n_mand = int((grp["type"] == "mandatory").sum())
        tag = "  ·  current week" if wk == latest else ""
        title = (f"{week_label(wk)}{tag}  ·  {plural(len(grp), 'problem')}  ·  {n_mand} mandatory  ·  "
                 f"{grp['points'].sum():g} points")
        with st.expander(title, expanded=(wk == latest)):
            t = grp[["id", "problem", "platform", "tier", "points", "type", "link", "notes"]].copy()
            cfg = {"id": "ID", "problem": "Problem", "platform": "Platform", "tier": "Tier",
                   "points": st.column_config.NumberColumn("Pts", format="%g"),
                   "type": "Type", "notes": "Notes",
                   "link": st.column_config.LinkColumn("Link", display_text="Open")}
            if me is not None:
                t.insert(0, "status", t["id"].map(lambda i: "Solved" if i in my_solved.index else "Not found yet"))
                t["file"] = t["id"].map(lambda i: my_solved.loc[i, "filename"] if i in my_solved.index
                                        else f"{i}.cpp or {i}.py")
                cfg.update({"status": "Status", "file": "File"})
            styled = t.style.map(lambda v: TIER_CSS.get(v, ""), subset=["tier"])
            if me is not None:
                styled = styled.map(lambda v: "color:#7fe0d4;font-weight:600" if v == "Solved"
                                    else "color:#9fb0d0", subset=["status"])
            st.dataframe(styled, hide_index=True, width="stretch", column_config=cfg)

    locked = problems[problems["active"] & ~problems["visible"]]
    for wk, grp in locked.groupby("week"):
        opens = grp["visible_from"].dropna().min()
        if pd.notna(opens):
            days = (opens - today).days
            away = "tomorrow" if days == 1 else f"in {days} days" if days > 1 else "today"
            when = f"opens {opens:%d %b} ({away})"
        else:
            when = "opens soon"
        st.markdown(f'<div class="wl-lock rise"><b>{week_label(wk)}</b> &nbsp;·&nbsp; {when} '
                    f'&nbsp;·&nbsp; {plural(len(grp), "problem")}</div>', unsafe_allow_html=True)

# ----------------------------------------------------------------- leaderboard
with tab_board:
    if board.empty:
        st.info("The leaderboard will appear once mentees have submitted their repos.")
    else:
        scorers = board[board["points"] > 0]
        podium = scorers.head(3)
        cols = st.columns(3)
        for i, (_, r) in enumerate(podium.iterrows()):
            rank = int(r["rank"])
            you = '<span class="wl-you">YOU</span>' if me is not None and r["username"] == me_user else ""
            cls = "wl-card rise" + (" first" if i == 0 else "") + (" me" if you else "")
            pts = float(r["points"])
            pts_html = (f'<i class="cnt" style="--v:{int(pts)}" aria-label="{int(pts)}"></i>'
                        if pts == int(pts) else f"{pts:g}")
            cols[i].markdown(
                f'<div class="{cls}" style="--d:{0.1 + i * 0.18:.2f}s">'
                f'<div class="wl-badge" style="background:{BADGE.get(rank, "#9fb0d0")}">{rank}</div>'
                f'<div class="wl-name">{html.escape(str(r["name"]))}{you}</div>'
                f'<div class="wl-pts">{pts_html}<span> pts</span></div>'
                f'<div class="wl-meta">{int(r["solved"])} solved &nbsp;·&nbsp; '
                f'mandatory {int(r["mandatory_done"])}/{int(r["mandatory_total"])}</div></div>',
                unsafe_allow_html=True)
        if podium.empty:
            st.info("No points yet. The podium fills up as solutions are found.")

        shown = board if show_full else board.head(top_n)
        rest = shown.iloc[len(podium):]
        if not show_full:
            rest = rest[rest["points"] > 0]
        if not rest.empty:
            st.markdown("&nbsp;")
            t = rest[["rank", "name", "points", "solved", "mandatory_done"]].copy()
            mand_total = max(int(board["mandatory_total"].iloc[0]), 1)

            def hl(row):
                on = me is not None and row["name"] == me["name"]
                return ["background-color:#2b2812" if on else "" for _ in row]

            st.dataframe(
                t.style.apply(hl, axis=1), hide_index=True, width="stretch",
                column_config={
                    "rank": "Rank", "name": "Name", "solved": "Solved",
                    "points": st.column_config.NumberColumn("Points", format="%g"),
                    "mandatory_done": st.column_config.ProgressColumn(
                        f"Mandatory (of {mand_total})", min_value=0, max_value=mand_total, format="%d"),
                })
        if not show_full and len(board) > top_n:
            st.caption(f"Showing the top {top_n} of {len(board)} mentees.")
        if me is not None and me["name"] not in set(shown["name"]):
            st.info(f"Your position: rank {int(me['rank'])} with {me['points']:g} points.")
        st.caption("Points come from every listed problem with a file found. "
                   "Ties go to whoever reached their score first.")

# ----------------------------------------------------------------------- rules
with tab_rules:
    links = []
    if settings["template_repo_url"]:
        links.append(f"[Template repo]({settings['template_repo_url']})")
    if settings["resources_url"]:
        links.append(f"[Resources]({settings['resources_url']})")
    if links:
        st.markdown("  ·  ".join(links))
    st.markdown(
        """
### Submitting your solutions
1. Create your repo from the template (**Use this template**, then **Create a new repository**) and make it **Public**.
2. Submit your repo link once through the Google Form, and choose a **codename** (at least 6 characters,
   not your real name or a password you use elsewhere). It lets you see which of your solutions were found.
3. Add one file per problem, named with the problem ID: `W1-05.cpp` or `W1-05_counting_rooms.py`.
   Capital letters don't matter, and anywhere in the repo counts. `.cpp` and `.py` are accepted.
4. Two versions of the same problem count once.

### Points and the leaderboard
- Only problems from the official lists count, and each counts once.
- Points follow the tier: Easy 1, Medium 2, Hard 3 (deliverables are marked on their rows).
- Ties go to whoever reached their score first, based on commit times.
- Files are counted when the mentors run the check, so new solutions can take a day to appear.

### Writing your own solutions
- Discuss ideas freely, but write your own code. Copying someone's code or pasting AI-generated solutions defeats the point.
- Mentors may review any submitted file at the end and ask you to explain it. Solutions that turn out not to be your own won't count, and the certificate may be withheld.
"""
    )

# ---------------------------------------------------------------------- footer
updated = results["first_seen"].max() if not results.empty else pd.NaT
fc1, fc2 = st.columns([4, 1], vertical_alignment="center")
fc1.caption(f"Results updated: {updated:%d %b %Y}" if pd.notna(updated) else "No results yet.")
if fc2.button("Refresh data"):
    st.cache_data.clear()
    st.rerun()

if settings["credits"]:
    st.markdown(f'<div class="wl-credits">{html.escape(settings["credits"])}</div>', unsafe_allow_html=True)

if st.query_params.get("admin") == "1":
    with st.expander("Data checks (admin)"):
        issues = p_issues + c_issues
        wk = problems.groupby("week").agg(rows=("id", "count"), active=("active", "sum"),
                                          visible_now=("visible", "sum"))
        lock = problems[problems["active"] & ~problems["visible"]]
        wk["locked"] = lock.groupby("week").size().reindex(wk.index).fillna(0).astype(int)
        wk["opens"] = lock.groupby("week")["visible_from"].min().reindex(wk.index)
        st.caption("Problems per week as the app reads them (a week with no active rows is not shown at all).")
        st.dataframe(wk.reset_index(), hide_index=True, width="stretch")
        if issues:
            for i in issues:
                st.write("- " + i)
        else:
            st.write("No problems found.")
