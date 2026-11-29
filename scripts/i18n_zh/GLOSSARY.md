# Floppy 简体中文翻译 · 术语表与规则（所有译者必须遵守）

Floppy 是一个自托管的「看过 / 读过 / 玩过 / 听过」追踪网站（类似豆瓣标记 + Trakt）。用户是中国大陆、香港的普通朋友。
译文目标：**自然、简洁、像国内成熟 App 的界面文案**（参考豆瓣、哔哩哔哩、Apple 中文界面），不要机翻腔。繁体版由程序从简体转换，所以这里只写**简体中文**。

## 硬性规则（违反即返工）

1. **占位符原样保留**：`%(name)s`、`%(count)d`、`%s`、`%d`、`%%`、`{label}`、`{0}`、`${x}`、`__x__` 等，一个都不能少、不能改名、不能多；可以调整位置以符合中文语序。
2. **HTML / 标记原样保留**：`<a href="…">`、`<strong>`、`<br>`、`<code>`、属性、实体（`&amp;` `&nbsp;`）、Markdown 符号；只翻译标签之间的文字。URL、邮箱、代码、环境变量名（如 `TRAKT_API`、`REGISTRATION`）、命令、文件名、键名（Esc、Enter）不翻译。
3. **首尾空白保持一致**：原文以空格开头/结尾，译文也要以空格开头/结尾（这些是拼接用的片段，例如 `" or "` → `" 或 "`，`", and "` → `"、"`… 注意保留首尾空格）。原文结尾有换行 `\n` 的保留。
4. **专有名词不译**：Floppy、TMDB/TMDb、TVDB、Trakt、MyAnimeList、AniList、Kitsu、IGDB、Steam、PlayStation、Xbox、Plex、Jellyfin、Emby、Sonarr、Radarr、Kapowarr、Mylar3、Audiobookshelf、Storyteller、Stremio、Last.fm、Koito、GPodder、Komga、Kavita、BoardGameGeek/BGG、ComicVine、Hardcover、Google Books、Open Library、MusicBrainz、Rotten Tomatoes（可写「烂番茄」）、Metacritic、OpenCritic、IMDb、Discord、Apprise、Webhook、API、URL、OAuth、OIDC、CSV、JSON、iCal、HDR、DLC、PWA、Catppuccin Mocha、Dracula 等主题名。
5. **复数**：中文没有复数。条目带 `p`（plural）时只给**一个**译文，按「带数量」的语义写（如 `%(count)s item` / `%(count)s items` → `%(count)s 项`）。
6. **大写标签**（`AIR DATES`、`AUTHOR`）按正常中文写（「播出日期」「作者」），不要保留大写含义。
7. 数字与占位符和中文之间：`%(count)s 项`、`第 %(value_1)s 集` 这类**加一个半角空格**（与 Apple 中文界面一致）；紧凑缩写（`%(count)sh`、`%(count)smin`、`%(count)sd`、`%(count)smo`）译成 `%(count)s小时`、`%(count)s分钟`、`%(count)s天`、`%(count)s个月`（不加空格，保持紧凑）。
8. 句子用全角标点（，。：？！「」→ 用中文引号“”或「」均可，统一用“”）；按钮、标签、菜单项**不加句号**。省略号用「…」。
9. 日期格式示例（`D/M/YYYY`、`DD.MM.YYYY: 12.08.2025`）里的格式代码原样保留。
10. 不确定含义时看 `ref`（出处文件）和同一批里相邻条目；`ctx` 是 Django msgctxt，同一个英文在不同 ctx 下可以译得不同。
11. 不要省略信息，不要添加原文没有的内容。长段说明文字要完整翻译。

## 术语（统一用法）

| English | 简体中文 |
|---|---|
| Movie / Movies | 电影 |
| TV Show / TV / Show / Series（剧） | 剧集 |
| Season | 季（第 N 季） |
| Episode | 集（第 N 集）；单独做名词时「剧集分集」→ 一般就写「集」或「单集」 |
| Anime | 动画（番剧语境可用「动画」） |
| Manga | 漫画 |
| Comic / Comics | 美漫（指 ComicVine 来源的欧美漫画）；Comic Issue →「美漫单期」；Comic volume →「美漫合集」 |
| Book / Books | 书籍 |
| Audiobook | 有声书 |
| Game / Games | 游戏 |
| Board Game | 桌游 |
| Music | 音乐；Album 专辑；Artist 艺人；Track 曲目；Discography 作品集 |
| Podcast | 播客；Podcast episode 播客单集 |
| Media | 作品（泛指所有媒体条目时）；Media type 作品类型 |
| Item / Title（作品） | 条目 / 作品（Title 表示作品名时译「标题」或「片名」视上下文） |
| Library | 媒体库 |
| Collection（实体收藏，如蓝光、实体书） | 收藏；Collected 已收藏；Collection entry 收藏记录 |
| List / Custom List | 列表 / 自定义列表 |
| Watchlist | 想看清单 |
| Tag | 标签 |
| Status | 状态 |
| Planning | 计划中（想看/想读的统称） |
| In Progress | 进行中 |
| Watching / Reading / Playing / Listening | 在看 / 在读 / 在玩 / 在听 |
| Completed | 已完成 |
| Paused / On hold | 已暂停 |
| Dropped | 已弃（按钮「放弃」）|
| Rewatch / Rewatching | 重看 / 重看中（书：重读；游戏：重玩）|
| Progress | 进度 |
| Score / Rating | 评分 |
| Review | 评价 |
| Notes | 备注 |
| Play / Plays（播放、游玩次数） | 播放 / 次播放（游戏语境：游玩） |
| Watch (动作) / Add watch | 观看 / 添加观看记录 |
| Listen / Add listen | 收听 / 添加收听记录 |
| Check-in | 签到（实时在看/在玩的打卡）|
| History / Activity | 历史记录 / 动态 |
| Statistics / Stats | 统计 |
| Calendar | 日历 |
| Discover | 发现 |
| Search | 搜索 |
| Home | 首页 |
| Settings / Preferences | 设置 / 偏好设置 |
| Account | 账号 |
| Profile | 个人资料 |
| Password | 密码 |
| Sign in / Log in | 登录；Sign out / Log out 退出登录；Sign up 注册 |
| Import / Export | 导入 / 导出 |
| Integration / Connection / Connect | 集成 / 连接 / 连接 |
| Sync | 同步 |
| Provider / Source（数据来源） | 数据源 / 来源 |
| Metadata | 元数据 |
| Cast / Crew | 演员 / 制作人员 |
| Director / Writer / Creator | 导演 / 编剧 / 主创 |
| Release / Release date | 发行 / 发行日期（电影：上映日期）|
| Air date / Airs | 播出日期 / 播出 |
| Runtime / Duration | 时长 |
| Genre | 类型 |
| Platform | 平台 |
| Franchise | 系列 |
| Edition | 版本 |
| Format（媒介格式） | 格式 |
| Tier / Tier list | 等级 / 等级榜 |
| Recommendation | 推荐 |
| Notification | 通知 |
| Token / API key | 令牌 / API 密钥 |
| Webhook | Webhook |
| Admin | 管理员 |
| User | 用户 |
| Theme / Appearance | 主题 / 外观 |
| Dark / Light | 深色 / 浅色 |
| Save / Cancel / Delete / Edit / Add / Remove | 保存 / 取消 / 删除 / 编辑 / 添加 / 移除 |
| Apply / Reset / Clear | 应用 / 重置 / 清除 |
| Filter / Sort | 筛选 / 排序 |
| Ascending / Descending | 升序 / 降序 |
| Enabled / Disabled | 已启用 / 已停用 |
| Loading… | 加载中… |
| Unknown | 未知 |
| Streak | 连续天数（Current Streak 当前连续） |
| Heatmap | 热力图 |
| Danger Zone | 危险操作 |

## 输出格式

读取 `chunks/cN.json`（数组，每项 `i` 编号、`s` 英文、可选 `p` 复数形式、`ctx`、`ref`、`note`），
写出 `out/cN.json`：**一个 JSON 对象 `{ "<i>": "<简体译文>", … }`，必须覆盖本块每一个 `i`**，UTF-8，不要别的字段。
写完后自己用 Python 校验：条目数一致、每条占位符集合与原文相同、HTML 标签序列相同、首尾空格一致。
