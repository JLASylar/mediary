"""Regenerate the Traditional Chinese catalogs from the Simplified ones.

    python scripts/i18n_zh/hant.py          # writes src/locale/zh_Hant/LC_MESSAGES/{django,djangojs}.po

zh_Hans is the reviewed source of truth. zh_Hant = a phrase table that swaps mainland UI vocabulary for the
wording Hong Kong / Taiwan apps use (设置 -> 設定, 登录 -> 登入 ...), then OpenCC s2tw for character forms.
Placeholders, HTML tags and entities are never passed through OpenCC.
Needs: pip install opencc-python-reimplemented polib. Compile afterwards: scripts/i18n_zh/compile.sh
"""
import os
import re

import opencc
import polib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LOCALE = os.path.join(ROOT, "src", "locale")

# Applied to the Simplified text before s2tw; longest keys first. Whole UI terms only, never single characters.
HANT_PHRASES = {
    "数字版": "數位版", "实体版": "實體版", "退出登录": "登出", "登录": "登入", "账号": "帳戶", "账户": "帳戶", "设置": "設定", "默认": "預設",
    "视频": "影片", "信息": "資訊", "网络": "網絡", "文件夹": "資料夾", "文件": "檔案", "导入": "匯入",
    "导出": "匯出", "屏幕": "螢幕", "菜单": "選單", "鼠标": "滑鼠", "搜索": "搜尋", "链接": "連結",
    "支持": "支援", "加载": "載入", "程序": "程式", "应用程序": "應用程式",
    "服务器": "伺服器", "缓存": "快取", "日志": "日誌", "剪贴板": "剪貼簿",
    "二维码": "QR 碼", "条形码": "條碼", "通过": "透過", "创建": "建立",
    "保存": "儲存", "删除": "刪除", "粘贴": "貼上", "复制链接": "複製連結", "质量": "品質",
    "分辨率": "解析度", "批量": "批次", "实时": "即時", "在线": "線上", "离线": "離線", "全屏": "全螢幕",
    "博客": "網誌", "头像": "頭像", "动漫": "動畫", "番剧": "動畫", "桌游": "桌遊", "美漫": "美漫",
    "有声书": "有聲書", "列表": "清單", "想看清单": "想看清單",
    "筛选": "篩選", "用户名": "用戶名稱", "后台": "後台", "平台": "平台", "台词": "對白",
    "邮箱": "電郵", "电子邮件": "電郵", "邮件": "電郵", "通知": "通知", "集成": "整合", "同步": "同步",
}
_RE = re.compile("|".join(map(re.escape, sorted(HANT_PHRASES, key=len, reverse=True))))
_KEEP = re.compile(r"(%\([A-Za-z0-9_]+\)[sdifr]|%[sdifr%]|\{[A-Za-z0-9_]*\}|<[^>]+>|&[a-z]+;)")
_CC = opencc.OpenCC("s2tw")


def to_hant(text):
    parts = _KEEP.split(text)
    return "".join(p if k % 2 else _CC.convert(_RE.sub(lambda m: HANT_PHRASES[m.group(0)], p))
                   for k, p in enumerate(parts))


def main():
    for domain in ("django", "djangojs"):
        po = polib.pofile(os.path.join(LOCALE, "zh_Hans", "LC_MESSAGES", domain + ".po"), wrapwidth=0)
        po.metadata["Language"] = "zh_Hant"
        po.metadata["Language-Team"] = "繁體中文"
        for e in po:
            if e.msgstr:
                e.msgstr = to_hant(e.msgstr)
            for k, v in list(e.msgstr_plural.items()):
                e.msgstr_plural[k] = to_hant(v)
        out = os.path.join(LOCALE, "zh_Hant", "LC_MESSAGES", domain + ".po")
        # Not po.save(): on Windows it writes CRLF; the repo keeps LF.
        with open(out, "w", encoding="utf-8", newline="") as handle:
            handle.write(str(po))
        print("zh_Hant", domain, len(po), "entries")


if __name__ == "__main__":
    main()
