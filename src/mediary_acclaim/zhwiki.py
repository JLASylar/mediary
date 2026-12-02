"""Read the Chinese-language film awards from Chinese Wikipedia's ceremony pages.

Wikidata knows only a handful of winners for the Golden Horse, Hong Kong Film
and Golden Rooster awards and almost no nominees. Chinese Wikipedia has a page
per ceremony ("第44屆金馬獎") with every category, nominee and winner, so the
pack for these bodies is compiled from those pages instead (facts only: who was
nominated for what, and who won). Used by ``manage.py mediary_awards_pack
--zhwiki``; nothing here runs on a page request.

Two table layouts cover these pages:

* one row per nominee, the winner marked with a gold dot or set in bold;
* one row per category: winner cells, then a cell listing every nominee.
"""

import re
import time
from urllib.parse import unquote

import requests

from mediary_acclaim import wikidata

API = "https://zh.wikipedia.org/w/api.php"
SECTION = re.compile(r"入圍|入围|得獎名單|得奖名单|提名|獲獎|获奖|獎項|奖项")
FILM_CATEGORY = re.compile(r"影片|電影|电影|故事片|劇情片|剧情片|紀錄片|纪录片|動畫|动画|短片|外語片|外语片|美術片|美术片|科教片|戲曲片|戏曲片|兒童片|儿童片|節目|节目|劇集|剧集|連續劇|连续剧|電視劇|电视剧|作品")
PERSON_CATEGORY = re.compile(r"導演|导演|演員|演员|主角|配角|編劇|编剧|攝影|摄影|剪輯|剪辑|剪接|音樂|音乐|美術設計|美术设计|美術指導|造型|錄音|录音|音效|新人|主持人|成就|貢獻|贡献")
GRID_HEAD = re.compile(r"最佳|最受|獎$|奖$|大獎|大奖|男主|女主|男配|女配|成就|新人|貢獻|贡献")
COLUMN_HEAD = re.compile(r"片名|作品$|名單|名单|公司|嘉賓|嘉宾|頒獎|颁奖|者$|^獎項$|^奖项$|備註|备注|結果|结果")
SKIP_CATEGORY = re.compile(r"時間|时间|典禮|典礼|嘉賓|嘉宾|節目名|統計|统计|評審|评审|流程|表演|追思|緬懷|缅怀|收視|收视|參考|参考|外部|相關|相关|記者|记者|播出|媒體|媒体|紀事|纪事|機制|机制|多項|多项")
NOMINEE_LIST = re.compile(r"提名名單|提名名单|入圍名單|入围名单|提名者|入圍者名單|候選|候选")
PRESENTER = re.compile(r"頒獎|颁奖|引言|主持|備註|备注|出品|公司|國家|国家|地區|地区")
PERSON_HEAD = re.compile(r"入圍者|入围者|得獎者|得奖者|獲獎者|获奖者|姓名|人選|人选|導演|导演|演員|演员|編劇|编剧|得主")
WORK = re.compile(r"《([^》]+)》")
ROLE_PREFIX = re.compile(r"^\s*(?:作?詞|作?词|作?曲|主?唱|填詞|填词|編曲|编曲|演唱|歌曲)\s*[：:]\s*")
VACANT = re.compile(r"從缺|从缺|空缺|無|无|—|-")
YEAR = re.compile(r"((?:19|20)\d\d)年\s*\d{1,2}月\s*\d{1,2}日")

# body id -> ceremony page pattern, ceremony numbers, and the name the body's
# categories carry on Wikidata ("金馬獎最佳導演"), used to keep their ids.
BODIES = {
    "Q28054019": {"page": "第{n}屆金馬獎", "first": 1, "prefix": "金馬獎"},
    "Q19409": {"page": "第{n}屆香港電影金像獎", "first": 1, "prefix": "香港電影金像獎"},
    "Q1011572": {"page": "第{n}届中国电影金鸡奖", "first": 1, "prefix": "金雞獎", "labels": {"en": "Golden Rooster Awards", "zh-hans": "中国电影金鸡奖", "zh-hant": "中國電影金雞獎"}},
    "Q369606": {"page": "第{n}届大众电影百花奖", "first": 1, "prefix": "百花獎", "labels": {"en": "Hundred Flowers Awards", "zh-hans": "大众电影百花奖", "zh-hant": "大眾電影百花獎"}},
    "Q594504": {"page": "第{n}屆亞洲電影大獎", "first": 1, "prefix": "亞洲電影大獎", "labels": {"en": "Asian Film Awards", "zh-hans": "亚洲电影大奖", "zh-hant": "亞洲電影大獎"}},
    "Q5579213": {"page": "第{n}屆金鐘獎", "first": 1, "prefix": "金鐘獎", "labels": {"en": "Golden Bell Awards", "zh-hans": "金钟奖", "zh-hant": "金鐘獎"}},
}


class Fetcher:
    """Paced requests to Chinese Wikipedia and Wikidata with the project's User-Agent."""

    def __init__(self, session=None, pause=0.4):
        self.session = session or requests.Session()
        self.pause = pause

    def get(self, params):
        time.sleep(self.pause)
        response = self.session.get(API, params={**params, "format": "json"}, timeout=40,
                                    headers={"User-Agent": wikidata.USER_AGENT})
        response.raise_for_status()
        return response.json()

    def page(self, title, variant):
        """Rendered HTML of a page in one script variant, or '' when there is no such page."""
        data = self.get({"action": "parse", "page": title, "prop": "text", "redirects": 1, "variant": variant,
                         "disabletoc": 1, "disableeditsection": 1})
        return ((data.get("parse") or {}).get("text") or {}).get("*", "")

    def qids(self, titles):
        """``{page title: Wikidata id}`` for article titles (redirects followed)."""
        found = {}
        titles = sorted(set(titles))
        for start in range(0, len(titles), 50):
            data = self.get({"action": "query", "prop": "pageprops", "ppprop": "wikibase_item", "redirects": 1,
                             "titles": "|".join(titles[start:start + 50])})
            query = data.get("query") or {}
            back = {}
            for step in (query.get("normalized") or []) + (query.get("redirects") or []):
                back.setdefault(step["to"], []).append(step["from"])
            for page in (query.get("pages") or {}).values():
                qid = (page.get("pageprops") or {}).get("wikibase_item")
                if not qid:
                    continue
                names, queue = {page["title"]}, [page["title"]]
                while queue:
                    for source in back.get(queue.pop(), []):
                        if source not in names:
                            names.add(source)
                            queue.append(source)
                for name in names:
                    found[name] = qid
        return found


def _clean(text):
    text = re.sub(r"\[\s*\d+\s*\]|\s+", " ", text or "")
    return re.sub(r"^[^\w《〈「（(]+|[\s/／、，,：:–－—\-]+$", "", text.strip())


def _href(tag):
    link = tag if tag.name == "a" else None
    href = link.get("href", "") if link else ""
    if href.startswith("/wiki/") and ":" not in href and "redlink" not in href:
        return unquote(href[6:]).replace("_", " ").split("#")[0]
    return ""


def _pieces(cell):
    """A cell as works (inside 《》) and people (outside), each ``(text, page title or '')``."""
    works, people = [], []
    links = {}
    for link in cell.find_all("a"):
        title = _href(link)
        if title:
            links.setdefault(_clean(link.get_text()), title)
    for junk in cell.find_all(["sup", "style", "small"]):
        junk.decompose()
    text = re.sub(r"[（(][^（()）]*[）)]", "", cell.get_text(" ", strip=True))
    for name in WORK.findall(text):
        name = _clean(name)
        if name and not VACANT.fullmatch(name):
            works.append((name, links.get(name, "")))
    rest = re.sub(r"[飾饰]演?\s*[^、，,《]*", "", WORK.sub("、", text))
    for part in re.split(r"[、，,/／;；\n]|(?<=[一-鿿])\s+(?=[一-鿿])", rest):
        part = _clean(ROLE_PREFIX.sub("", part).split("：")[0])
        if part and len(part) <= 40 and not re.fullmatch(r"[\W\d]+", part) and not VACANT.fullmatch(part):
            people.append((part, links.get(part, "")))
    return works, people


def _rows(table):
    """Table rows as lists of cells with rowspans carried down, plus the header texts."""
    grid, carry = [], {}
    header = []
    for row in table.find_all("tr"):
        if row.find_parent("table") is not table:
            continue
        cells = row.find_all(["th", "td"], recursive=False)
        if not header and cells and all(cell.name == "th" for cell in cells):
            header = [_clean(cell.get_text()) for cell in cells for _span in range(int(cell.get("colspan") or 1))]
            continue
        line, column, queue = [], 0, list(cells)
        while queue or column in carry:
            if column in carry:
                cell, left = carry[column]
                line.append(cell)
                if left <= 1:
                    del carry[column]
                else:
                    carry[column] = (cell, left - 1)
                column += 1
                continue
            cell = queue.pop(0)
            span = int(re.sub(r"\D", "", cell.get("rowspan") or "") or 1)
            for _again in range(int(re.sub(r"\D", "", cell.get("colspan") or "") or 1)):
                line.append(cell)
                if span > 1:
                    carry[column] = (cell, span - 1)
                column += 1
        if line:
            grid.append((row, line))
    return header, grid


def _is_winner(row, line):
    if row.find("img", src=re.compile(r"Gold|gold|Yes|Trophy|trophy|Star")):
        return True
    marked = [cell for cell in line if cell.get_text(strip=True)]
    return bool(marked) and bool(marked[0].find("b")) and len(marked[0].find("b").get_text(strip=True)) >= len(marked[0].get_text(strip=True)) * 0.6


def parse_table(table):
    """Entries ``[{work, people, won}]`` of one category table (either layout)."""
    header, grid = _rows(table)
    entries = []
    listing = next((index for index, name in enumerate(header) if NOMINEE_LIST.search(name)), None)
    if listing is not None:
        for _row, line in grid:
            if listing >= len(line):
                continue
            win_works, win_people = [], []
            for index, cell in enumerate(line[:listing]):
                works, people = _pieces(_copy(cell))
                win_works += works
                if not works and not PRESENTER.search(header[index] if index < len(header) else ""):
                    win_people += people
            items = line[listing].find_all("li") or [line[listing]]
            winners = {name for name, _ in win_works}
            winner_people = {name for name, _ in win_people}
            listed = []
            for item in items:
                works, people = _pieces(_copy(item))
                if not works and not people:
                    continue
                by_work = bool(winners & {name for name, _ in works}) if winners else None
                by_people = bool(winner_people & {name for name, _ in people}) if winner_people else None
                listed.append({"work": works[0] if works else None, "people": people, "won": False, "_w": by_work, "_p": by_people})
            # The winner is the nominee whose film and name both match; when the
            # names are written differently, the one nominee for the winning film.
            strict = [one for one in listed if one["_w"] is not False and one["_p"] is not False and (one["_w"] or one["_p"])]
            loose = [one for one in listed if one["_w"]]
            for one in strict or (loose if len(loose) == 1 else []):
                one["won"] = True
            for one in listed:
                one.pop("_w"), one.pop("_p")
            entries += listed
            if not any(one["won"] for one in listed) and (win_works or win_people):
                entries.append({"work": win_works[0] if win_works else None, "people": win_people, "won": True})
        return entries
    person_columns = [index for index, name in enumerate(header) if PERSON_HEAD.search(name) and not PRESENTER.search(name)]
    skip = {index for index, name in enumerate(header) if PRESENTER.search(name)}
    for row, line in grid:
        work, people = None, []
        for index, cell in enumerate(line):
            if index in skip:
                continue
            works, names = _pieces(_copy(cell))
            if works and work is None:
                work = works[0]
            if names and not works and (index in person_columns or not person_columns):
                people += names
            elif names and index in person_columns:
                people += names
        if work is None and not people:
            continue
        entries.append({"work": work, "people": people[:6], "won": _is_winner(row, line)})
    if entries and not any(entry["won"] for entry in entries):
        # No winner is marked anywhere: the table lists winners only (honorary awards, early years).
        for entry in entries:
            entry["won"] = True
    return entries


def _copy(tag):
    from bs4 import BeautifulSoup

    return BeautifulSoup(str(tag), "html.parser")


def _year(soup):
    """The ceremony's year: the infobox date when there is one, else the first full date in the text."""
    box = soup.find("table", class_=re.compile("infobox"))
    if box is not None:
        for row in box.find_all("tr"):
            head = row.find("th")
            if head is not None and re.search(r"日期|時間|时间", head.get_text()):
                found = re.search(r"((?:19|20)\d\d)年", row.get_text(" ", strip=True))
                if found:
                    return int(found.group(1))
    lead = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p", limit=4))
    found = YEAR.search(lead) or YEAR.search(soup.get_text(" ", strip=True)[:6000])
    return int(found.group(1)) if found else None


def _category_name(text):
    return _clean(re.sub(r"[（(][^（()）]*[）)]", "", re.sub(r"\[\s*\d+\s*\]", "", text or "")))


def _items(cell):
    """The nominees of a cell: its list items, else its lines, each with whether it is set in bold."""
    found = cell.find_all("li")
    if not found:
        soup = _copy(cell)
        for br in soup.find_all("br"):
            br.replace_with("\n")
        root = soup.find(True)
        parts = [part for part in re.split(r"\n+", root.decode_contents() if root is not None else "") if _clean(_copy_text(part))]
        found = [_copy(f"<div>{part}</div>").div for part in parts] if len(parts) > 1 else [cell]
    out = []
    for item in found:
        if item.find("li") is not None and item.name == "li":
            item = _copy(str(item))
            for nested in item.find_all(["ul", "ol"]):
                nested.decompose()
        text = item.get_text(strip=True)
        bold = "".join(b.get_text(strip=True) for b in item.find_all("b"))
        out.append((item, bool(text) and len(bold) >= len(text) * 0.5))
    return out


def _copy_text(markup):
    return _copy(markup).get_text(" ", strip=True)


def _nominee(item, category):
    """One nominee as ``(work, people)``; without 《》 a dash or the category decides which is the film."""
    works, people = _pieces(_copy(item))
    if works:
        return works[0], people
    text = re.sub(r"[（(][^（()）]*[）)]", "", item.get_text(" ", strip=True))
    links = {_clean(link.get_text()): _href(link) for link in item.find_all("a") if _href(link)}
    halves = re.split(r"\s*[–－—]\s*|\s+-\s+", text, maxsplit=1)
    if len(halves) == 2 and _clean(halves[1]):
        name = _clean(halves[1])
        return (name, links.get(name, "")), [(_clean(part), links.get(_clean(part), "")) for part in re.split(r"[、，,/／]", halves[0]) if _clean(part)]
    if people and FILM_CATEGORY.search(category) and not PERSON_CATEGORY.search(category):
        name = _clean(re.split(r"\s*/\s*", text)[0]) if text else people[0][0]
        return (name, links.get(name, people[0][1])), []
    return None, people


def _vacant(item):
    return bool(VACANT.fullmatch(_clean(re.sub(r"[《》]", "", item.get_text(" ", strip=True)))))


def _mark_winners(entries, flags, vacant=False):
    """Bold marks the winner; a list with no bold at all leads with it (unless the award went to nobody)."""
    if vacant and not any(flags):
        return entries
    if any(flags):
        for entry, flag in zip(entries, flags, strict=True):
            entry["won"] = flag
    elif entries:
        entries[0]["won"] = True
    return entries


def parse_grid(table):
    """Categories of a grid table: a row of category names, then cells of nominees under each."""
    found, names, columns = [], [], {}
    for row in table.find_all("tr"):
        if row.find_parent("table") is not table:
            continue
        cells = row.find_all(["th", "td"], recursive=False)
        if not cells:
            continue
        if all(cell.name == "th" for cell in cells):
            for index, bucket in sorted(columns.items()):
                if bucket["entries"]:
                    found.append({"name": names[index], "entries": _mark_winners(bucket["entries"], bucket["flags"], bucket["vacant"])})
            names, columns = [_category_name(cell.get_text(" ", strip=True)) for cell in cells], {}
            continue
        for index, cell in enumerate(cells):
            if index >= len(names) or not names[index] or SKIP_CATEGORY.search(names[index]):
                continue
            bucket = columns.setdefault(index, {"entries": [], "flags": [], "vacant": False})
            for item, bold in _items(cell):
                if _vacant(item):
                    bucket["vacant"] = True
                    continue
                work, people = _nominee(item, names[index])
                if work is None and not people:
                    continue
                bucket["entries"].append({"work": work, "people": people[:6], "won": False})
                bucket["flags"].append(bold)
    for index, bucket in sorted(columns.items()):
        if bucket["entries"]:
            found.append({"name": names[index], "entries": _mark_winners(bucket["entries"], bucket["flags"], bucket["vacant"])})
    return found


def parse_ledger(table):
    """Categories of a ledger table: one row per category, its name first, its nominees next."""
    found = []
    _header, grid = _rows(table)
    for _row, line in grid:
        if len(line) < 2:
            continue
        name = _category_name(line[0].get_text(" ", strip=True))
        if not name or SKIP_CATEGORY.search(name):
            continue
        entries, flags, vacant = [], [], False
        for item, bold in _items(line[1]):
            if _vacant(item):
                vacant = True
                continue
            work, people = _nominee(item, name)
            if work is None and not people:
                continue
            entries.append({"work": work, "people": people[:6], "won": False})
            flags.append(bold)
        if entries:
            found.append({"name": name, "entries": _mark_winners(entries, flags, vacant)})
    return found


def _layout(table):
    """Which of the layouts a top-level table uses: 'grid', 'ledger' or 'rows'."""
    first = next((row for row in table.find_all("tr") if row.find_parent("table") is table), None)
    if first is None:
        return "rows"
    heads = [_clean(cell.get_text(" ", strip=True)) for cell in first.find_all(["th", "td"], recursive=False)]
    all_heads = all(cell.name == "th" for cell in first.find_all(["th", "td"], recursive=False))
    if len(heads) >= 2 and re.fullmatch(r"獎項|奖项|獎項名稱|奖项名称|類別|类别", heads[0]) and re.search(r"獲獎|获奖|得獎|得奖|入圍|入围|提名", heads[1]):
        return "ledger"
    named = [head for head in heads if GRID_HEAD.search(head) and not COLUMN_HEAD.search(head)]
    if all_heads and heads and len(named) >= max(1, len(heads) * 0.6):
        return "grid"
    return "rows"


def parse_page(html):
    """``(year, [{name, entries}])`` of a ceremony page."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    year = _year(soup)
    categories, current, inside = [], None, False

    def add(name, entries):
        target = next((category for category in categories if category["name"] == name), None)
        if target is None:
            target = {"name": name, "entries": []}
            categories.append(target)
        target["entries"] += entries

    for node in soup.find_all(["h2", "h3", "h4", "table"]):
        if node.name == "h2":
            inside = not SKIP_CATEGORY.search(node.get_text())
            current = None
            continue
        if not inside:
            continue
        if node.name in ("h3", "h4"):
            name = _category_name(node.get_text())
            current = None if SKIP_CATEGORY.search(name) else name
            continue
        if node.find_parent("table") is not None or re.search(r"infobox|navbox", " ".join(node.get("class") or [])):
            continue
        layout = _layout(node)
        if layout == "grid":
            for category in parse_grid(node):
                add(category["name"], category["entries"])
        elif layout == "ledger":
            for category in parse_ledger(node):
                add(category["name"], category["entries"])
        elif current is not None:
            entries = parse_table(node)
            if entries:
                add(current, entries)
    return year, categories

def _ceremonies(body, fetcher, through, log):
    """Yield ``(year, hant categories, hans categories)`` for every ceremony page of a body."""
    spec = BODIES[body]
    missing, number, last = 0, spec.get("first", 1), 0
    while missing < 3 and number < 120:
        title = spec["page"].format(n=number)
        number += 1
        hant = fetcher.page(title, "zh-tw")
        if not hant:
            missing += 1
            continue
        missing = 0
        year, categories = parse_page(hant)
        if not year or not categories:
            log(f"  {title}: nothing read (year {year}, {len(categories)} categories)")
            continue
        if last and year <= last:
            # The first date in the text is not always the ceremony's (a page may open with
            # last year's): ceremonies never share a year, so this one follows the previous.
            log(f"  {title}: read {year}, taken as {last + 1}")
            year = last + 1
        last = year
        if year > through:
            continue
        _year, simplified = parse_page(fetcher.page(title, "zh-cn"))
        yield title, year, categories, simplified


def _same_shape(left, right):
    return len(left) == len(right) and all(len(a["entries"]) == len(b["entries"]) for a, b in zip(left, right, strict=True))


def editions(body, fetcher=None, through=9999, log=print, known_categories=None):
    """A body's whole history from its ceremony pages, in the pack's shape (see wikidata.editions)."""
    fetcher = fetcher or Fetcher()
    known_categories = known_categories or {}
    raw, titles = [], set()
    for title, year, categories, simplified in _ceremonies(body, fetcher, through, log):
        paired = simplified if _same_shape(categories, simplified) else categories
        raw.append((year, categories, paired))
        for category in categories:
            for entry in category["entries"]:
                for _text, page in ([entry["work"]] if entry["work"] else []) + entry["people"]:
                    if page:
                        titles.add(page)
        log(f"  {title}: {year}, {len(categories)} categories, {sum(len(c['entries']) for c in categories)} entries")
    qids = fetcher.qids(titles)
    entities = wikidata._entities(sorted(set(qids.values())), "labels|claims", fetcher.session)
    names = {qid: wikidata._names(entity) for qid, entity in entities.items()}

    def named(hant, hans):
        text, page = hant
        qid = qids.get(page, "") if page else ""
        label = names.get(qid) if qid else None
        if label and (label.get("zh-hant") or label.get("en")):
            return qid, label
        return qid, {"en": "", "zh-hant": text, "zh-hans": hans[0] if hans else text}

    years, used = {}, {}
    for year, categories, paired in raw:
        out = []
        for category, twin in zip(categories, paired, strict=True):
            listed = []
            for entry, other in zip(category["entries"], twin["entries"], strict=True):
                people = [named(person, other["people"][index] if index < len(other["people"]) else person)[1]
                          for index, person in enumerate(entry["people"][:6])]
                if entry["work"]:
                    qid, label = named(entry["work"], other["work"] or entry["work"])
                    work = {"id": qid, "name": label}
                    entity = entities.get(qid) or {}
                    for prop, field in wikidata.WORK_IDS.items():
                        value = wikidata._first_text(entity, prop)
                        if value:
                            work[field] = value
                elif people:
                    work, people = {"id": "", "name": people[0]}, people[1:]
                else:
                    continue
                listed.append({"won": entry["won"], "work": work, "people": people})
            if not listed:
                continue
            listed.sort(key=lambda item: not item["won"])
            identity = known_categories.get(category["name"]) or f"zh:{body}:{category['name']}"
            used[identity] = True
            out.append({"id": identity, "name": {"en": "", "zh-hant": category["name"], "zh-hans": twin["name"]}, "entries": listed})
        if out:
            years[year] = {"year": year, "categories": out}
    return {"categories": list(used), "years": years}
