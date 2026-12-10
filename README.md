# Shortest Path, Longest Wait: tracker app

A read-only Streamlit app. It shows the problem lists, a leaderboard with a top-3 podium, and a private
per-mentee view that opens when a mentee types their codename.
Mentees submit nothing here: they submit their repo link through the Google Form, and the mentors
run the check script and paste its results into the Results tab.

## Run locally (sample data)

    pip install -r requirements.txt
    streamlit run app.py

With no sheet links configured it uses the files in `data/` and shows a "sample data" notice.
Add `?admin=1` to the URL to see the data-checks panel (unknown IDs, future commit times,
mentees missing from the Repos tab).

## Go live

1. In the tracker Google Sheet, open each tab, then **File > Share > Publish to web**, pick that **one tab**
   (never "Entire document"), choose **CSV**, and copy the link. Do this for Problems, Results, Repos and Settings.
2. **Where the links go**
   - Local run: copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the four links
     (or set `WIDS_PROBLEMS_URL`, `WIDS_RESULTS_URL`, `WIDS_REPOS_URL`, `WIDS_SETTINGS_URL`).
   - Streamlit Community Cloud: deploy this repo, then paste the same `[urls]` block into the app's
     **Settings > Secrets**.
   - The repo-checking script (separate ops repo) uses `WIDS_REPOS_URL` and `WIDS_PROBLEMS_URL` as environment variables.
   - Do not write the links into the code or commit `secrets.toml`: this repo is public.
3. The app re-reads the sheets about every minute (Google itself can lag a few minutes after you paste new results).

**Sample data vs live data:** with no links set, the app shows the sample data. As soon as any link is set it
switches to live mode, and a missing link (other than Settings, which has defaults) shows an error instead of
falling back to sample rows, so real and demo mentees can never mix.

Do not publish the Google Form's response tab: it has LDAP emails and roll numbers. The tracker's Repos tab
should only contain `name, github_username, repo_url, submitted_at, codename`, filled by formula from the
private responses sheet. Rows whose username is a sheet error (such as `#REF!`) are ignored.

## Sheet layout (header names must match; order doesn't matter)

**Problems** (mentors edit): `id, week, type, platform, problem, link, tier, points, visible_from, active, notes`
- `id` like `W1-04`, never changed or reused. `type` is `mandatory` or `optional` (informational only).
- `visible_from` is YYYY-MM-DD (blank means visible now). `active=no` hides a problem from the list
  but people who solved it keep their points.

**Results** (pasted from the script's `results.csv`): `mentee, problem_id, filename, commit_time_utc, commit_url, first_seen, flag`
- `mentee` is the GitHub username. `flag` is blank or `FUTURE`. Points are looked up from Problems by ID.

**Repos**: `name, github_username, repo_url, submitted_at, codename`
- `codename` is chosen by the mentee in the Google Form (set a minimum length of 6 in the form).
  Typing it in the app shows their rank, which problems were found, and the filename the checker looks for.
  Matching ignores case. A codename shared by two mentees matches nobody and is listed in the admin panel.
- The Repos tab is published as CSV, so codenames are readable by anyone who has that link.
  Keep the links only in the Streamlit secrets.

**Settings**: `key, value` rows. All optional; the defaults work.
- `leaderboard_top_n` (default 10), `show_full_leaderboard` (yes/no)
- `template_repo_url`, `resources_url` (shown in the Rules tab)
- `credits` - one line shown at the bottom, for example `Mentors: A & B · WiDS 6.0`
- `announcement` - one line shown in a gold strip under the title; leave blank to hide it
- `bg_dim` - how dark the overlay on a custom background image is, 0 to 0.9 (default 0.55)

## Look and feel

- **Fonts:** titles use Bricolage Grotesque and body text uses Inter, both loaded from Google Fonts (a plain
  system font is used if they are blocked). The data tables keep Streamlit's own font.
- **Background:** a built-in navy gradient with a faint network pattern. To use your own image, put one file named
  `background.jpg` (or `.jpeg`, `.png`, `.webp`) in `static/`. It is served through Streamlit's static file
  serving, which `.streamlit/config.toml` switches on. Use a dark, low-detail image of about 1920x1080 under 500 KB,
  and tune `bg_dim` if text is hard to read. Remove the file to go back to the default.
- **Animations:** pure CSS (rising cards, a drawing logo, counting numbers, a glow on first place). They are switched
  off for visitors whose device asks for reduced motion. All the styling is in the `STYLE` block at the top of `app.py`.

## Scoring (all in `scoring.py`)

- Every listed problem with a file counts once, worth its points. No weekly cap.
- Rank by points, then by the commit time of the latest counted file (earlier wins).
  Identical points and time share a rank. `FUTURE`-flagged rows use `first_seen` instead.
- Results rows with unknown IDs are ignored and listed in the admin panel.

## Tests

    pip install pytest
    python -m pytest tests
