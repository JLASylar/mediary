<p align="center">
  <img alt="Mediary" src="src/static/img/mediary-mark.svg" width="120" />
</p>

<h1 align="center">Mediary</h1>

<p align="center">
  <b>看过的，都记得。</b> A self-hosted diary for everything you watch, read, play and listen to —<br>
  with a cinematic interface, a full Simplified / Traditional Chinese UI and a people map of your library.
</p>

<p align="center">
  <img alt="首页：正在看 / 正在玩的海报弧 · Home: the arc of what you are watching and playing" src="docs/screenshots/mediary/home.jpg" width="100%" />
</p>

| 库画布 · Library canvas | 详情页 · Detail page |
|---|---|
| <img alt="上千张海报按类型聚成一团团，可拖拽缩放" src="docs/screenshots/mediary/canvas.jpg" /> | <img alt="详情页：海报、你的评分、口碑" src="docs/screenshots/mediary/detail.jpg" /> |
| 整个片库是一张可以拖、可以缩放的画布，按类型 / 年代 / 评分 / 状态 / 人物重新聚拢。<br>Your whole library on one canvas you can drag and zoom, regrouped by genre, decade, rating, status or people. | 海报、你的评分和记录在上，各家口碑和奖项在海报下方。<br>Poster, your own score and history on top; reception and awards under the poster. |
| **人物关系图 · People map** | **历届奖项 · Award ceremonies** |
| <img alt="人物关系图：这部作品的主创，以及他们在你库里的其他作品" src="docs/screenshots/mediary/people-map.jpg" /> | <img alt="金马奖 2007：每个类别的获奖与提名，标出你看过的" src="docs/screenshots/mediary/awards.jpg" /> |
| 点一个人，看他在你库里还演过、导过什么。<br>Pick a person to see what else of theirs is in your library. | 奥斯卡、金马、金像、金鸡、金钟等历届名单随项目自带，看过的会标出来。<br>Past ceremonies (Oscars, Golden Horse, Hong Kong Film Awards, Golden Rooster, Golden Bell …) ship with the project, with what you have seen marked. |

<p align="center">
  <img alt="手机首页 · Phone home" src="docs/screenshots/mediary/phone-home.jpg" width="260" />
  &nbsp;&nbsp;
  <img alt="手机详情页的口碑与奖项 · Reception and awards on a phone" src="docs/screenshots/mediary/phone-reception.jpg" width="260" />
</p>

---

## 这是什么 · What it is

**Mediary** 是自托管的影视 / 游戏 / 书 / 音乐 / 播客追踪与日记工具，是 [Floppy](https://github.com/dannyvfilms/Floppy) 的分支版本；Floppy 本身源自 [Yamtrack](https://github.com/FuzzyGrim/Yamtrack)。

Mediary is a modified version of **Floppy** by [dannyvfilms](https://github.com/dannyvfilms), which began as a fork of **Yamtrack** by [FuzzyGrim](https://github.com/FuzzyGrim). Almost all of the tracking engine — providers, imports, integrations, statistics, the API — is their work. Thank you to both projects and their contributors. 🙏

What Mediary adds on top (full dated list: [`docs/MEDIARY-CHANGES.md`](docs/MEDIARY-CHANGES.md)):

- **简体 / 繁體中文界面**：全部界面文字可翻译；繁体由简体经 OpenCC + 港台用语表生成（`scripts/i18n_zh/`）。中文片名（TMDB / Steam / IGDB 译名，可选豆瓣）。
- **新界面**：没有左侧固定菜单，改为浮动顶栏 + ⌘K 全局搜索 + 手机底部标签栏；深色电影感主题「Mediary」。
- **首页**：3D 弧形「在看 / 在玩」海报、数字滚动的年度数据带、横移的「最近看完」、「想看」海报墙。
- **库画布**：上千张海报可拖拽缩放，按类型 / 年代 / 评分 / 状态 / 人物重新聚类；网格视图照旧保留。
- **详情页**：海报跨页过渡、人物关系图（点一个人，看他在你库里的其他作品）。
- **手机记录**：「记一笔」一步完成 搜索 → 选择 → 状态 / 评分 / 进度；卡片长按快捷操作；详情页底部操作条。
- **豆瓣评分**（可选，`MEDIARY_DOUBAN=false` 关闭）：缓存、限速、失败时静默不显示。
- 详情页不显示「线上观看」（watch providers）面板。

Upstream documentation, feature list and integrations guide: [`docs/UPSTREAM-README.md`](docs/UPSTREAM-README.md) and the [Floppy wiki](https://github.com/dannyvfilms/Floppy/wiki).

## 部署 · Deploy

Mediary is built from this repository with the upstream `Dockerfile`; configuration is the same as Floppy's (`docs/deployment.md`, `docs/install.md`).

```sh
git clone https://github.com/JLASylar/mediary.git
cd mediary
docker build -t mediary:local .
```

Then use the upstream `docker-compose.yml`, replacing `image: ghcr.io/dannyvfilms/floppy:latest` with `image: mediary:local`, and set at least `SECRET` (and `ALLOWED_HOSTS` / `CSRF` for your domain). An existing Floppy database works as is: Mediary only adds migrations (a theme choice and the optional Douban cache table), so **back up `db/` before switching** — migrations cannot be undone.

Mediary-specific settings:

| Variable | Default | Meaning |
|---|---|---|
| `MEDIARY_DOUBAN` | `True` | Fetch Douban ratings / Chinese titles in the background (≤ 1 request / 3 s). |
| `MEDIARY_DOUBAN_CARD_BADGE` | `True` | Show the Douban score badge on poster cards. |
| `MEDIARY_SOURCE_URL` | this repo | The "Source code" link in the footer and About page (AGPL §13). If you run a modified copy, point it at your source. |

Chinese titles: `python manage.py shell -c "from app import zh_titles_build as b; b.main()"` builds `db/zh-titles.json` (run it nightly, e.g. from cron).

## 跟进上游 · Staying in sync

Mediary keeps the upstream history. To pull in upstream fixes:

```sh
git remote add upstream https://github.com/dannyvfilms/Floppy.git
git fetch upstream --tags
git rebase <new upstream tag>     # conflicts concentrate in templates, locale and the shell
```

## 许可证 · License

[GNU AGPL-3.0](LICENSE), the same as Floppy and Yamtrack. If you run a modified Mediary for other people over a network, you must offer them its source code (AGPL §13) — the footer link (`MEDIARY_SOURCE_URL`) is there for that.

The Mediary name and logo are this fork's own; "Floppy" and "Yamtrack" and their logos belong to their authors and are used here only for attribution. Bundled fonts: Oswald and Noto Sans SC (SIL Open Font License, see `src/static/fonts/*/OFL.txt`). Third-party service names and logos (TMDB, IGDB, Steam, Trakt, Douban …) belong to their owners.
