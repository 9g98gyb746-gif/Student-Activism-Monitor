# Student Activism Monitor

An automated monitor that scans the world's news for reports of repression of
student activists and shows them on a dashboard. It is a pilot from SAIH, the
Norwegian Students' and Academics' International Assistance Fund, and a work in
progress.

**Dashboard:** https://9g98gyb746-gif.github.io/Student-Activism-Monitor/

The monitor finds leads. It does not verify them. Read the article, and check
the story against other sources, before using it in a report or in advocacy.

## How it works

1. **Fetch.** GitHub Actions starts the monitor on a schedule. In practice it
   runs every few hours. It reads [GDELT's](https://www.gdeltproject.org/) Web
   NGrams files, which hold the text of news articles from around the world, and
   continues from where the last run stopped.
2. **Match.** A story is recorded when its text contains both
   - a student phrase ("student protest", "movimiento estudiantil") or the name
     of an organisation the monitor follows, and
   - a word for repression ("arrested", "expelled", "detenidos").

   Ambiguous words such as "charged" only count when a protest, police or
   student word is close by. English and Spanish are covered. Spanish was added
   in December 2026.
3. **Tag.** Each story gets one of seven categories, and a country and region
   when these can be worked out. If they can't, the region is "Unclear".
4. **Publish.** The dashboard's data is rebuilt after every run.

The seven categories build on the forms of repression described in SAIH's
*Activism Under Attack* reports: physical violence and killings, arrests and
detention, legal harassment, institutional and academic sanctions,
surveillance and intimidation, smear campaigns, and visa and immigration
retaliation.

## What is where

| File | What it does |
| --- | --- |
| `config/categories.yaml` | All the search rules: phrases, terms, countries, and what to skip. Most changes happen here. |
| `scripts/fetch_ngrams.py` | Reads GDELT and records matching stories. |
| `scripts/build_site_data.py` | Turns the stories into the dashboard's data file. |
| `scripts/reset_monitor.py` | Archives the year and starts again. |
| `scripts/cleanup_rows.py` | Removes unwanted rows. See the warning below. |
| `docs/index.html` | The dashboard. |
| `data/hits.csv` | This year's stories, one row per article. |
| `data/ngrams_state.txt` | The last minute of news the monitor has read (UTC). |
| `data/` (other files) | Archives and rows removed earlier. |

## Workflows in the Actions tab

- **GDELT ngrams student activism monitor** runs by itself. If a run fails with
  a GitHub server error, run it again. Nothing is lost or counted twice.
- **Reset the monitor for a new year** runs by itself between 1 and 5 January,
  once the old year has been read to the end. It saves the old stories as
  `data/archive_<year>.csv` and starts an empty `hits.csv`.
- **One-off cleanup of hits.csv** is only run by hand. Always do a dry run first
  and read the list. Two of its rules look at headlines only and have removed
  real stories before.

## Making changes

- Propose changes in a pull request and test them on the stories in `hits.csv`.
- New columns in `hits.csv` go last.
- Organisation names can be at most four words, because GDELT stores text in
  four-word pieces.
- List Spanish words that have accents both with and without the accent.
- Losing a real story is worse than keeping some noise.

## Limits

- **Noise.** Some stories match by accident, such as crime reports that mention
  a student.
- **Uneven coverage.** Countries with little news in English or Spanish look
  quieter than they are.
- **Headlines only.** The article's text is not saved, so older stories can only
  be judged by their headline.
- **Duplicates.** The same story often appears in many outlets. The dashboard
  groups them, but `hits.csv` keeps every row.
- **Time.** The monitor usually runs a few hours behind the news.

Useful sources to check against: [Scholars at Risk](https://www.scholarsatrisk.org/),
[Front Line Defenders](https://www.frontlinedefenders.org/) and
[ACLED](https://acleddata.com/).
