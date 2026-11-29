# Mediary: changes from upstream

Mediary is a modified version of [Floppy](https://github.com/dannyvfilms/Floppy)
(dannyvfilms), which itself began as a fork of
[Yamtrack](https://github.com/FuzzyGrim/Yamtrack) (FuzzyGrim). Both are licensed
under the GNU AGPL-3.0, and so is Mediary. The upstream `LICENSE` file is kept as is.

This file is the "prominent notice" of modification that AGPL-3.0 section 5(a)
asks for: what Mediary changed, by area, and when. The base is upstream
`v26.11.26` (commit `70e3c53c7`, 2026-11-26). Dates are UTC. The source code of
the running version is linked from every page (footer, "Source code") and from
Settings → About; the link is the `MEDIARY_SOURCE_URL` setting.

## Language

- 2026-11-28 — Simplified and Traditional Chinese interface
  (`src/locale/zh_Hans`, `src/locale/zh_Hant`; Traditional is generated from
  Simplified by `scripts/i18n_zh/hant.py`), Chinese entries in the language
  choices, remaining hard-coded English in statistics, filters and React views
  routed through gettext.
- 2026-11-28 — Chinese display titles: `src/app/zh_titles.py` reads a title map
  kept outside the catalogue columns (`zh_titles_build.py` builds it from TMDB
  translations, Steam / IGDB and BoardGameGeek names).
- 2026-11-29 — Detail pages: translated field headings (no more title-cased
  English keys), episode / season counts and the "No synopsis available"
  placeholder.

## Look and navigation

- 2026-11-28 — New default theme "Mediary" (dark, amber accent; Oswald and Noto
  Sans SC self-hosted under the OFL); solid indigo buttons follow the theme
  accent.
- 2026-11-28 — The sidebar is replaced by a floating top bar, a phone tab bar
  and a Ctrl/⌘+K search overlay (`frontend/ui/TopNav.jsx`, `mountTopNav.jsx`,
  `SearchOverlay.jsx`).
- 2026-11-28 — Brand: the Mediary name, logo, favicons, PWA manifest and a
  sign-in intro animation. The Floppy and Yamtrack names are kept only for
  attribution.

## Pages

- 2026-11-28 — Home: a new island (poster arc of what is in progress, a year
  data band, a "recently finished" strip, a watchlist wall, the configured Home
  rows as poster shelves, a per-card quick sheet).
- 2026-11-28 — Library: a zoomable poster canvas that re-clusters by genre,
  decade, rating, status or people, next to the grid.
- 2026-11-28 — Detail: a people map (who else from this title is in my
  library), a poster → detail view transition, "where to watch" hidden.
- 2026-11-29 — Detail hero restyled (blurred artwork backdrop, large condensed
  title, key facts in a hairline grid); a sticky status / score / +1 bar on
  phones.
- 2026-11-29 — 「记一笔」 quick log from the top bar and the phone tab bar:
  search, pick, set status / score / progress, save in one sheet (public
  tracking API).

## Data and API

- 2026-11-28 — New read-only endpoint `GET /api/v1/people/graph/` (credits
  already stored locally, limited to the viewer's tracked titles).
- 2026-11-28 — HowLongToBeat search request updated to the site's current API.
- 2026-11-29 — Douban ratings and Chinese titles (`src/mediary_douban/`, its own
  model and migration): a background task matches items to Douban (IMDb id, or
  title + year) at most one request every 3 seconds, refreshes each item at most
  weekly and backs off when Douban refuses. The score shows next to the other
  ratings on detail pages and as an optional card badge; the Chinese title is
  one more source for the Chinese display titles. Set `MEDIARY_DOUBAN=false` to
  turn it off (`MEDIARY_DOUBAN_CARD_BADGE=false` hides only the badge). If
  Douban fails, pages show no Douban score.

## Credits and licence

- 2026-11-29 — Footer on every page and a section on Settings → About:
  "Mediary is built on Floppy (dannyvfilms) and Yamtrack (FuzzyGrim), licensed
  under AGPL-3.0", with links to both projects and to this fork's source code.

## Not changed

Upstream's database schema is untouched apart from the additive
`mediary_douban` table and the theme choice (`users` migration
`0160_mediary_theme`). Mediary keeps following upstream releases
(`git fetch upstream --tags`, then rebase).
