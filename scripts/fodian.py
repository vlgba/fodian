#!/usr/bin/env python3
"""fodian — 佛典統一檢索 CLI

四層主後端 + 三項考證輔助源，自動切換：
  1. 本地經庫 (~/佛经库, CBETA XML P5, 5039 部) —— 離線逐字精確檢索
  2. CBETA API (cbdata.dila.edu.tw)          —— 學術引用（冊/頁/欄/行）
  3. deerpark.app 公開 API                    —— 經題/元數據/導讀/辭典/故事/全文
  4. fojin MCP (mcp.fojin.ai)                 —— 引文核驗/跨藏平行文/歷代注疏/知識圖譜/39 部辭典
  輔助：CBETA 校訂考證資料庫 (revision) / DILA 佛經目錄規範 (catalog) / GRETIL 梵文校本 (sanskrit)

用法見 `fodian.py --help` 或各子命令 `--help`。
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

VERSION = "2.1.0"

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)

HOME = os.path.expanduser("~")
LIB = os.environ.get("CBETA_HOME", os.path.join(HOME, "佛经库"))
TXT_DIR = os.path.join(LIB, "经文")
CATALOG = os.path.join(LIB, "catalog.tsv")
DEERPARK = "https://deerpark.app"
DEERPARK_TIMEOUT = 8
CBETA_TIMEOUT = 7
FOJIN_MCP = os.environ.get("FOJIN_MCP_URL", "https://mcp.fojin.ai/mcp")
FOJIN_TIMEOUT = 20
# fojin 查詢磁盤緩存（默認 30 天；FODIAN_NO_CACHE=1 關閉，FODIAN_CACHE_TTL 秒數可調）
FOJIN_CACHE_DIR = os.environ.get("FODIAN_CACHE_DIR", os.path.join(HOME, ".cache", "fodian", "fojin"))
FOJIN_CACHE_TTL = int(os.environ.get("FODIAN_CACHE_TTL", str(30 * 86400)))
_NO_CACHE = bool(os.environ.get("FODIAN_NO_CACHE"))

# 考證輔助源（校訂考證 / 目錄規範 / GRETIL 梵文校本）
REVISION_DB = "https://revisiondb.cbeta.org/"
AUTHORITY_DB = "https://authority.dila.edu.tw/catalog/search.php"
GRETIL_BASE = "https://gretil.sub.uni-goettingen.de/gretil/"
BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}
# 常用梵文校本 registry（key → (版本說明, 相對 GRETIL_BASE 的路徑, 正文起始錨點)）
SANSKRIT_TEXTS = {
    "heart": [
        ("GRETIL 標準略本（未標校訂者）",
         "corpustei/transformations/html/sa_prajJApAramitAhRdayasUtra.htm",
         "Prajñāpāramitā-hṛdaya-sūtra"),
        ("Vaidya 1961 略本 saṃkṣiptamātṛkā（p. 97）",
         "1_sanskr/4_rellit/buddh/bsu054_u.htm",
         "Prajñāpāramitāhṛdayasūtram"),
        ("Vaidya 1961 廣本 vistaramātṛkā（pp. 98–99）",
         "1_sanskr/4_rellit/buddh/bsu053_u.htm",
         "Prajñāpāramitāhṛdayasūtram"),
    ],
}
# 歷代目錄 / 音義 / 校勘文獻（供 catalog --catalogs 查同本異譯與著錄）
CATALOG_WORKS = {
    "T2154": "開元釋教錄",
    "T2155": "開元釋教錄略出",
    "T2157": "貞元新定釋教目錄",
    "T2128": "一切經音義",
    "T2034": "歷代三寶紀",
    "X0532": "般若心經略疏小鈔",
}

COMMENTARY_WORDS = ("疏", "註", "注", "論", "義", "記", "解", "釋", "鈔", "科", "講", "述", "纂", "頌", "贊")

_CATALOG_ROWS = None
_BY_PATH = None
_BY_WORK = None


def _err(msg):
    print(f"[warn] {msg}", file=sys.stderr)


# ────────────────────────── 本地經庫 ──────────────────────────

def load_catalog():
    global _CATALOG_ROWS, _BY_PATH, _BY_WORK
    if _CATALOG_ROWS is not None:
        return _CATALOG_ROWS
    rows = []
    if os.path.isfile(CATALOG):
        with open(CATALOG, encoding="utf-8") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                rows.append(row)
    _CATALOG_ROWS = rows
    _BY_PATH = {}
    _BY_WORK = {}
    for r in rows:
        p = os.path.join(LIB, r.get("文件", ""))
        r["_path"] = p
        r["_work"] = sid_to_work_id(r.get("經號", ""))
        _BY_PATH[os.path.realpath(p)] = r
        _BY_PATH[p] = r
        _BY_WORK.setdefault(r["_work"], r)
    return rows


def sid_to_work_id(sid):
    """T08n0235 -> T0235; X01n0001 -> X0001; J01nA042 -> JA042"""
    m = re.match(r"^([A-Z]+)\d+[nN](.+)$", sid or "")
    return (m.group(1) + m.group(2)) if m else (sid or "")


def normalize_work_id(work):
    """接受 T0235 / T08n0235 / cbeta:T0235 / t0235，統一成 T0235"""
    w = (work or "").strip()
    if w.startswith("cbeta:"):
        w = w.split(":", 1)[1]
    w = w.upper()
    m = re.match(r"^([A-Z]+)\d+N(.+)$", w)
    if m:
        w = m.group(1) + m.group(2)
    return w


def _py_find(phrase, root):
    """無 grep/rg 時的純 Python 兜底逐字檢索（如 Windows）"""
    out = []
    for dirpath, _, files in os.walk(root):
        for fn in files:
            if not fn.endswith(".txt"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, encoding="utf-8", errors="ignore") as f:
                    if phrase in f.read():
                        out.append(p)
            except Exception:
                continue
    return out


def local_find(phrase, canon=None, timeout=90):
    """本地逐字檢索（優先 rg，其次 grep，最後純 Python），返回命中文件路徑列表"""
    if not phrase or not os.path.isdir(TXT_DIR):
        return []
    root = os.path.join(TXT_DIR, canon) if canon else TXT_DIR
    if not os.path.isdir(root):
        return []
    rg = shutil.which("rg")
    if rg:
        cmd = [rg, "-l", "-F", "--glob", "*.txt", "-e", phrase, root]
    else:
        cmd = ["grep", "-rFl", "--include=*.txt", "-e", phrase, root]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return [ln for ln in r.stdout.splitlines() if ln.strip()]
    except FileNotFoundError:
        return _py_find(phrase, root)
    except Exception as e:
        _err(f"local search failed: {e}")
        return []


def make_snippet(path, phrase, ctx=60):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except Exception:
        return ""
    i = text.find(phrase)
    end = i + len(phrase) if i >= 0 else -1
    if i < 0:
        pat = re.compile(r"\s*".join(map(re.escape, phrase)))
        m = pat.search(text)
        if m:
            i, end = m.start(), m.end()
    if i < 0:
        return ""
    lo = max(0, i - ctx)
    hi = min(len(text), end + ctx)
    s = re.sub(r"\s+", " ", text[lo:hi]).strip()
    return ("…" if lo > 0 else "") + s + ("…" if hi < len(text) else "")


def rank_rows(paths):
    """把命中路徑映射為 catalog 行並按『原始經文優先』排序"""
    load_catalog()
    seen, rows = set(), []
    for p in paths:
        r = _BY_PATH.get(os.path.realpath(p)) or _BY_PATH.get(p)
        if not r:
            continue
        key = r["經號"]
        if key in seen:
            continue
        seen.add(key)
        rows.append(r)

    def score(r):
        title = r.get("經名", "")
        s = 0.0
        if any(w in title for w in COMMENTARY_WORDS):
            s += 100
        if r.get("部類") != "T":
            s += 20
        s += min(len(title), 40) / 40.0
        try:
            s += min(int(r.get("文件字節數") or 0), 3_000_000) / 3_000_000.0
        except Exception:
            pass
        return s

    rows.sort(key=score)
    return rows


def row_brief(r):
    return {
        "work_id": r["_work"],
        "sid": r.get("經號", ""),
        "title": r.get("經名", ""),
        "byline": r.get("譯著", ""),
        "canon": r.get("部類名", r.get("部類", "")),
        "link": f"{DEERPARK}/cbeta/{r['_work']}",
    }


def local_file_for_work(work_id):
    load_catalog()
    return _BY_WORK.get(work_id)


# ────────────────────────── 在線後端 ──────────────────────────

def _ssl_ctx():
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl._create_unverified_context()


def http_get(url, timeout=DEERPARK_TIMEOUT, headers=None, data=None):
    hdrs = {
        "User-Agent": f"fodian-skill/{VERSION}",
        "Accept": "application/json, text/markdown;q=0.9, text/plain;q=0.8, */*;q=0.5",
    }
    if headers:
        hdrs.update(headers)
    body = urllib.parse.urlencode(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, headers=hdrs, data=body)
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as resp:
        return resp.read().decode("utf-8", "replace")


def dp_json(path):
    try:
        return json.loads(http_get(DEERPARK + path))
    except Exception as e:
        _err(f"deerpark unreachable ({path.split('?')[0]}): {e}")
        return None


def dp_text(path):
    try:
        return http_get(DEERPARK + path)
    except Exception as e:
        _err(f"deerpark unreachable ({path.split('?')[0]}): {e}")
        return None


_fojin_seq = 0


def _cache_file(tool, key):
    return os.path.join(FOJIN_CACHE_DIR, tool, key[:2], key + ".json")


def _cache_get(tool, key):
    if _NO_CACHE:
        return None
    try:
        with open(_cache_file(tool, key), encoding="utf-8") as f:
            obj = json.load(f)
        if time.time() - float(obj.get("ts", 0)) <= FOJIN_CACHE_TTL:
            return obj.get("data")
    except Exception:
        pass
    return None


def _cache_put(tool, key, data):
    if _NO_CACHE:
        return
    try:
        p = _cache_file(tool, key)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "tool": tool, "data": data}, f, ensure_ascii=False)
        os.replace(tmp, p)
    except Exception:
        pass


def fojin_call(tool, arguments, timeout=FOJIN_TIMEOUT):
    """調用 fojin MCP（streamable HTTP, 匿名只讀）工具，返回解析後的 dict；失敗返回 None。

    成功結果寫入本地磁盤緩存（FOJIN_CACHE_DIR），命中緩存時即使斷網也能返回；
    --no-cache 或 FODIAN_NO_CACHE=1 可跳過緩存。
    """
    global _fojin_seq
    key = hashlib.sha1(
        (tool + "\x00" + json.dumps(arguments, sort_keys=True, ensure_ascii=False)).encode("utf-8")
    ).hexdigest()
    hit = _cache_get(tool, key)
    if hit is not None:
        return hit
    _fojin_seq += 1
    payload = json.dumps({
        "jsonrpc": "2.0", "id": _fojin_seq, "method": "tools/call",
        "params": {"name": tool, "arguments": arguments},
    }).encode("utf-8")
    raw = None
    for attempt in range(2):
        req = urllib.request.Request(
            FOJIN_MCP, data=payload, method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "User-Agent": f"fodian-skill/{VERSION}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(1.5)
                continue
            _err(f"fojin unreachable ({tool}): HTTP {e.code}")
            return None
        except Exception as e:
            _err(f"fojin unreachable ({tool}): {e}")
            return None
    data = None
    try:
        data = json.loads(raw)
    except Exception:
        for line in raw.splitlines():
            if line.startswith("data:"):
                try:
                    data = json.loads(line[5:].strip())
                    break
                except Exception:
                    continue
    if not isinstance(data, dict):
        _err(f"fojin bad response ({tool})")
        return None
    if data.get("error"):
        _err(f"fojin error ({tool}): {data['error'].get('message')}")
        return None
    res = data.get("result") or {}
    text = "".join(c.get("text", "") for c in (res.get("content") or []) if c.get("type") == "text")
    if res.get("isError"):
        _err(f"fojin tool error ({tool}): {text[:200]}")
        return None
    try:
        out = json.loads(text)
    except Exception:
        out = {"text": text}
    if isinstance(out, dict) and out.get("error"):
        _err(f"fojin: {out['error']}")
        return None
    _cache_put(tool, key, out)
    return out


_cbeta_api = None


def cbeta():
    global _cbeta_api
    if _cbeta_api is None:
        try:
            from cbeta_api import CbetaAPI
            _cbeta_api = CbetaAPI(
                timeout=CBETA_TIMEOUT, max_retries=1, retry_delay=0.5,
                rate_limit=10, cache_expire=3600,
            )
        except Exception as e:
            _err(f"cbeta_api unavailable: {e}")
            _cbeta_api = False
    return _cbeta_api or None


_S2T = None


def _load_s2t():
    global _S2T
    if _S2T is None:
        m = {}
        p = os.path.join(SCRIPTS_DIR, "data", "s2t.txt")
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("#") or "\t" not in line:
                        continue
                    k, v = line.rstrip("\n").split("\t", 1)
                    if k and v:
                        m[k] = v
        except Exception:
            pass
        _S2T = m
    return _S2T


_S2T_PHRASES = None
_S2T_MAXLEN = 0


def _load_s2t_phrases():
    """詞組例外表（最長匹配優先）：修正逐字轉換的常見錯誤，如 云何->雲何"""
    global _S2T_PHRASES, _S2T_MAXLEN
    if _S2T_PHRASES is None:
        m = {}
        p = os.path.join(SCRIPTS_DIR, "data", "s2t_phrases.txt")
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("#") or "\t" not in line:
                        continue
                    k, v = line.rstrip("\n").split("\t", 1)
                    if k and v:
                        m[k] = v
        except Exception:
            pass
        _S2T_PHRASES = m
        _S2T_MAXLEN = max((len(k) for k in m), default=0)
    return _S2T_PHRASES


def to_traditional(text):
    """本地簡→繁：詞組例外表（最長匹配）+ 字表（離線、快）；表不可用時退回 CBETA sc2tc 在線轉換"""
    m = _load_s2t()
    if m:
        phrases = _load_s2t_phrases()
        out, i, n = [], 0, len(text)
        while i < n:
            matched = False
            if _S2T_MAXLEN:
                for L in range(min(_S2T_MAXLEN, n - i), 1, -1):
                    seg = text[i:i + L]
                    if seg in phrases:
                        out.append(phrases[seg])
                        i += L
                        matched = True
                        break
            if not matched:
                out.append(m.get(text[i], text[i]))
                i += 1
        return "".join(out)
    api = cbeta()
    if not api:
        return text
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out = api.sc2tc(text)
        return (out or text).strip()
    except Exception:
        return text


_VARIANTS = None


def _load_variants():
    """異體字等價群組：char -> 同組其他字。Local, offline."""
    global _VARIANTS
    if _VARIANTS is None:
        groups = []
        p = os.path.join(SCRIPTS_DIR, "data", "variants.txt")
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    line = line.split("#", 1)[0].strip()
                    if line:
                        chars = line.split()
                        if len(chars) > 1:
                            groups.append(set(chars))
        except Exception:
            pass
        m = {}
        for g in groups:
            for ch in g:
                m.setdefault(ch, set()).update(g - {ch})
        _VARIANTS = m
    return _VARIANTS


def variant_forms(text, cap=32):
    """把字串中每個異體字展開為所有等價寫法（含原字），限量 cap 防止爆炸。"""
    vm = _load_variants()
    forms = [""]
    for ch in text:
        opts = [ch] + sorted(vm.get(ch, ()))
        nxt = [a + b for a in forms for b in opts]
        if len(nxt) > cap:
            return forms
        forms = nxt
    return list(dict.fromkeys(forms))


def search_variants(q, canon=None):
    """簡繁＋異體寫法都搜並合併去重；返回 (trad, used, merged_paths)"""
    trad = to_traditional(q)
    # 簡/繁兩種寫法，再各自展開異體；去重且限量
    variants = list(dict.fromkeys(
        v for base in ({trad, q}) for v in variant_forms(base)
    ))
    seen, merged, counts = set(), [], []
    for v in variants:
        hs = local_find(v, canon=canon)
        counts.append((v, len(hs)))
        for h in hs:
            rp = os.path.realpath(h)
            if rp not in seen:
                seen.add(rp)
                merged.append(h)
    used = next((v for v, n in counts if n), trad)
    return trad, used, merged


def snippet_for(path, phrases, ctx=50):
    """按候選短語依次嘗試摘錄（簡繁任一種命中即可）"""
    for ph in phrases:
        if not ph:
            continue
        s = make_snippet(path, ph, ctx=ctx)
        if s:
            return s
    return ""


def cb_find_source(phrase):
    api = cbeta()
    if not api:
        return None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = api.find_source(phrase)
        if r and not r.get("error") and r.get("work"):
            return r
    except Exception as e:
        _err(f"cbeta find_source failed: {e}")
    return None


# ────────────────────────── 輸出輔助 ──────────────────────────

def emit(obj, as_json, lines=None):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        if lines is None:
            lines = [json.dumps(obj, ensure_ascii=False, indent=2)]
        print("\n".join(lines))


def strip_html(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", s).strip()


def clip(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n] + f"…（截斷，共 {len(s)} 字）"


# ────────────────────────── 子命令 ──────────────────────────

def cmd_source(args):
    q = args.query.strip()
    trad, used, hits = search_variants(q)
    ranked = rank_rows(hits)
    phrases = [used, trad, q]

    cb = cb_find_source(used)
    primary = None
    warnings = []

    if cb:
        load_catalog()
        row = _BY_WORK.get(cb["work"])
        primary = {
            "work_id": cb["work"],
            "sid": row.get("經號") if row else "",
            "title": cb.get("title") or (row.get("經名") if row else ""),
            "byline": cb.get("byline") or (row.get("譯著") if row else ""),
            "citation": cb.get("citation", ""),
            "lb": cb.get("lb", ""),
            "link": f"{DEERPARK}/cbeta/{cb['work']}",
            "local_file": row["_path"] if row else None,
            "snippet": snippet_for(row["_path"], phrases, ctx=70) if row else "",
            "verified_local": bool(row),
        }
        if not row:
            warnings.append("CBETA 定位到此經，但本地經庫未找到對應文件")
    elif ranked:
        r = ranked[0]
        primary = {
            "work_id": r["_work"],
            "sid": r.get("經號", ""),
            "title": r.get("經名", ""),
            "byline": r.get("譯著", ""),
            "citation": f"《{r.get('經名', '')}》（CBETA {r['_work']}）",
            "lb": "",
            "link": f"{DEERPARK}/cbeta/{r['_work']}",
            "local_file": r["_path"],
            "snippet": snippet_for(r["_path"], phrases, ctx=70),
            "verified_local": True,
        }
        warnings.append("CBETA 在線校驗不可用，出處由本地經庫給出（無冊頁欄行頁碼）")
    else:
        # 本地未命中，最後嘗試 deerpark 全文檢索
        # 2026-12 起改用 /api/search/fulltext：原典優先排序；這裡按 workId 去重，
        # 避免同一部經的多個 chunk 佔滿結果（呼應 deerpark 新排序規則）
        term = urllib.parse.quote(used, safe="")
        res = dp_json(f"/api/search/fulltext?q={term}&limit=20")
        raw_hits = (res or {}).get("results") or []
        works, seen_w = [], set()
        for h in raw_hits:
            wid = (h.get("workId") or "").replace("cbeta:", "")
            if not wid or wid in seen_w:
                continue
            seen_w.add(wid)
            works.append({"id": wid, "title": h.get("title", ""),
                          "byline": h.get("byline", ""),
                          "snippet": clip(strip_html(h.get("rawText") or h.get("text") or "")[:400], 300)})
        if works:
            w = works[0]
            primary = {
                "work_id": w["id"],
                "sid": "",
                "title": w["title"],
                "byline": w["byline"],
                "citation": f"《{w['title']}》（CBETA {w['id']}）",
                "lb": "",
                "link": f"{DEERPARK}/cbeta/{w['id']}",
                "local_file": None,
                "snippet": w["snippet"],
                "verified_local": False,
            }
            warnings.append("本地經庫未逐字命中，結果來自 deerpark 全文檢索（原典優先、已按經去重，請核對原文）")
        else:
            warnings.append("未找到出處")

    others = [row_brief(r) for r in ranked[:6] if not primary or r["_work"] != primary["work_id"]]
    sources = []
    if ranked:
        sources.append(f"本地經庫（{LIB}，CBETA XML P5，{len(load_catalog())} 部）")
    if cb:
        sources.append("CBETA API（cbdata.dila.edu.tw）")
    if primary and (cb or not ranked):
        sources.append("deerpark.app")

    result = {
        "query": q,
        "traditional": used,
        "primary": primary,
        "local_hits": len(ranked),
        "other_hits": others,
        "sources": sources,
        "warnings": warnings,
    }

    lines = []
    if primary:
        lines.append("【原文】" + (primary["snippet"] or "（無本地原文片段）"))
        lines.append("【出處】" + (primary["citation"] or f"《{primary['title']}》"))
        if primary.get("byline"):
            lines.append("【譯者】" + primary["byline"])
        lines.append("【鏈接】" + primary["link"])
        if ranked:
            lines.append(f"【其他命中】本地經庫共 {len(ranked)} 部含此句" + (
                "，如：" + "、".join(f"《{o['title']}》（{o['work_id']}）" for o in others[:4]) if others else ""))
    for w in warnings:
        lines.append("【提示】" + w)
    lines.append("【來源】" + (" · ".join(sources) if sources else "無"))
    emit(result, args.json, lines)


def cmd_search(args):
    q = args.query.strip()
    trad, used, hits = search_variants(q, canon=args.canon)
    ranked = rank_rows(hits)
    if args.limit:
        ranked = ranked[: args.limit]
    items = []
    phrases = [used, trad, q]
    for r in ranked:
        b = row_brief(r)
        b["snippet"] = snippet_for(r["_path"], phrases, ctx=args.context)
        items.append(b)
    semantic, fojin_note = [], None
    if args.fojin:
        f = fojin_call("search_corpus", {"query": used, "limit": args.limit})
        if f is None:
            fojin_note = "fojin 語義檢索不可用，僅返回本地結果"
        else:
            for r in (f.get("results") or [])[: args.limit]:
                semantic.append({
                    "urn": r.get("urn"), "title": r.get("title_zh"),
                    "cbeta_id": r.get("cbeta_id"), "juan": r.get("juan_num"),
                    "text_id": r.get("text_id"),
                    "snippet": clip(strip_html(r.get("snippet", "")), 220),
                    "score": r.get("score"),
                })
    result = {"query": q, "traditional": used, "canon": args.canon, "count": len(ranked), "results": items}
    if args.fojin:
        result["fojin_semantic"] = semantic
        if fojin_note:
            result["warnings"] = [fojin_note]
    lines = [f"『{used}』本地經庫命中 {len(ranked)} 部" + (f"（部類 {args.canon}）" if args.canon else "")]
    for it in items:
        lines.append("")
        lines.append(f"《{it['title']}》（{it['sid']}，{it['canon']}）{('｜' + it['byline']) if it['byline'] else ''}")
        if it["snippet"]:
            lines.append("  " + it["snippet"])
        lines.append("  " + it["link"])
    if args.fojin:
        lines.append("")
        if fojin_note:
            lines.append("【提示】" + fojin_note)
        elif semantic:
            lines.append(f"── fojin 語義檢索（全庫，{len(semantic)} 條）──")
            for s in semantic:
                lines.append(f"● 《{s['title']}》（{s['cbeta_id'] or s['urn']}，卷{s['juan']}）")
                if s["snippet"]:
                    lines.append("  " + s["snippet"])
                if s.get("text_id"):
                    lines.append(f"  https://fojin.app/texts/{s['text_id']}/read?juan={s['juan']}")
        else:
            lines.append("── fojin 語義檢索：無結果 ──")
    emit(result, args.json, lines)


def cmd_read(args):
    work = normalize_work_id(args.work)
    juan = args.juan
    text, src = None, None
    md = dp_text(f"/api/v1/text/{urllib.parse.quote(work, safe='')}/{juan}")
    if md:
        text, src = md, "deerpark.app"
    else:
        row = local_file_for_work(work)
        if row and os.path.isfile(row["_path"]):
            with open(row["_path"], encoding="utf-8", errors="replace") as f:
                text = f.read()
            src = f"本地經庫（{row['_path']}）"
    if not text:
        r = fojin_call("resolve_urn", {"urn": f"fojin:cbeta/{work}.{juan}"})
        if r and r.get("exists") and r.get("text_id"):
            p = fojin_call("read_passage", {"text_id": r["text_id"], "juan_num": juan})
            if p and p.get("content"):
                text, src = p["content"], "fojin MCP（read_passage）"
    if not text:
        emit({"work": work, "error": "未找到經文（本地與在線均無）"}, args.json, [f"未找到經文：{work}"])
        sys.exit(1)
    full_len = len(text)
    out = clip(text, args.max_chars)
    result = {
        "work": work, "juan": juan, "source": src, "chars": full_len,
        "link": f"{DEERPARK}/cbeta/{work}/{juan}", "text": out,
    }
    lines = [f"【來源】{src}｜【閱讀】{result['link']}", "─" * 20, out]
    emit(result, args.json, lines)


def cmd_info(args):
    work = normalize_work_id(args.work)
    d = dp_json(f"/api/v1/work/{urllib.parse.quote(work, safe='')}")
    if d and not d.get("error"):
        # deerpark 2026-12 起絕大多數經有逐卷導讀（juanSummaries）；依 --juan 過濾、--limit 限量
        js = d.get("juanSummaries") or []
        if isinstance(js, list) and getattr(args, "juan", None):
            js = [x for x in js if x.get("juan") == args.juan]
        limit = getattr(args, "limit", 20)
        if isinstance(js, list) and limit:
            js = js[:limit]
        res = {
            "work": work, "source": "deerpark.app",
            "title": d.get("title"), "alias": d.get("alias"), "byline": d.get("byline"),
            "canon": d.get("canonName"), "category": d.get("category"),
            "juans": d.get("juans") or d.get("juans_count"),
            "chars": d.get("chars"), "hosted": d.get("hosted", True),
            "summary": d.get("summary"),
            "juan_summaries": js,
            "juan_summary_total": len(d.get("juanSummaries") or []),
            "link": (d.get("urls") or {}).get("read", f"{DEERPARK}/cbeta/{work}"),
        }
        lines = [
            f"《{res['title']}》" + (f"（別名：{res['alias']}）" if res.get("alias") else ""),
            f"【譯者】{res.get('byline') or '—'}｜【部類】{res.get('category') or '—'}",
            f"【卷數】{len(res['juans']) if isinstance(res['juans'], list) else res['juans']}｜【字數】{res.get('chars')}",
            f"【鏈接】{res['link']}",
        ]
        if not res["hosted"]:
            lines.append("【提示】deerpark 未收錄全文，僅有目錄信息")
        if res.get("summary"):
            lines.append("【AI 導讀】" + strip_html(res["summary"]))
        total = res["juan_summary_total"]
        if total:
            scope = f"（卷 {args.juan}）" if getattr(args, "juan", None) else ""
            lines.append(f"【AI 逐卷導讀】{total} 篇{scope}，呈現 {len(js)} 篇：")
            for x in js:
                jn = x.get("juan")
                txt = strip_html(x.get("summary", ""))
                lines.append(f"  卷 {jn}：{clip(txt, 300)}")
            if total > len(js):
                lines.append(f"  …其餘 {total - len(js)} 篇用 --juan N 或 --limit 調整")
        emit(res, args.json, lines)
        return
    row = local_file_for_work(work)
    if not row:
        emit({"work": work, "error": "未找到"}, args.json, [f"未找到：{work}"])
        sys.exit(1)
    res = row_brief(row)
    res.update({"extent": row.get("卷數"), "source": "本地經庫", "file": row["_path"]})
    lines = [
        f"《{res['title']}》（{res['sid']}）",
        f"【譯者】{res.get('byline') or '—'}｜【卷數】{res.get('extent') or '—'}｜【部類】{res.get('canon')}",
        f"【鏈接】{res['link']}",
        f"【本地文件】{row['_path']}",
        "【提示】deerpark 不可用，以上來自本地經庫目錄",
    ]
    emit(res, args.json, lines)


def cmd_title(args):
    q = args.query.strip()
    url = f"/api/search/title?q={urllib.parse.quote(q, safe='')}&limit={args.limit}"
    d = dp_json(url)
    if d and d.get("results") is not None:
        res = {"query": q, "source": "deerpark.app", "total": d.get("total"), "results": d.get("results", [])}
        lines = [f"經題搜索『{q}』：共 {res['total']} 條（deerpark.app）"]
        for r in res["results"]:
            wid = (r.get("id") or "").replace("cbeta:", "")
            lines.append(f"  《{r.get('title')}》{('（' + r['alias'] + '）') if r.get('alias') else ''} {r.get('byline') or ''}｜{r.get('sections')} 卷｜{r.get('chars')} 字｜{r.get('category') or ''}｜{DEERPARK}/cbeta/{wid}")
        emit(res, args.json, lines)
        return
    # 本地兜底
    load_catalog()
    rows = [r for r in load_catalog() if q in r.get("經名", "") or q in r.get("譯著", "")]
    rows = rows[: args.limit]
    res = {"query": q, "source": "本地經庫", "total": len(rows), "results": [row_brief(r) for r in rows]}
    lines = [f"經題搜索『{q}』：本地經庫命中 {len(rows)} 條（deerpark 不可用）"]
    for r in rows:
        lines.append(f"  《{r['經名']}》（{r['經號']}）{r.get('譯著') or ''}｜{r.get('卷數') or ''}")
    emit(res, args.json, lines)


def cmd_toc(args):
    work = normalize_work_id(args.work)
    d = dp_json(f"/api/v1/toc/{urllib.parse.quote(work, safe='')}")
    if not d or d.get("error"):
        emit({"work": work, "error": "deerpark 目錄不可用"}, args.json, [f"無法獲取目錄：{work}"])
        sys.exit(1)
    mulu = d.get("mulu") or []
    juans = d.get("juans") or []
    res = {"work": work, "source": "deerpark.app", "juans": len(juans), "mulu": mulu[: args.limit]}
    lines = [f"《{work}》目錄：{len(juans)} 卷，{len(mulu)} 個條目"]
    for m in mulu[: args.limit]:
        lines.append("  " * (m.get("indent") or 1) + f"{m.get('title')}（卷{m.get('juan')}，行 {m.get('lb')}）")
    if len(mulu) > args.limit:
        lines.append(f"  …其餘 {len(mulu) - args.limit} 條省略")
    emit(res, args.json, lines)


def _fojin_dict_entries(term, limit=10):
    d = fojin_call("lookup_dictionary", {"term": term, "limit": limit})
    if d is None:
        return None
    out = []
    for e in d.get("entries") or []:
        out.append({
            "dict": e.get("source_name") or e.get("source_code") or "",
            "headword": e.get("headword") or term,
            "lang": e.get("lang"),
            "expl": strip_html(e.get("definition") or ""),
        })
    return out


def _emit_fojin_dict(term, entries, args, note=None):
    res = {"term": term, "source": "fojin MCP（39 部辭典）", "entries": entries}
    if note:
        res["note"] = note
    lines = [f"【{term}】（fojin 39 部辭典，{len(entries)} 條）"]
    if note:
        lines.append("【提示】" + note)
    for e in entries:
        lines.append(f"● {e['dict']}：{clip(e['expl'], 400)}")
    emit(res, args.json, lines)


def cmd_dict(args):
    term = args.term.strip()
    if getattr(args, "fojin", False):
        entries = _fojin_dict_entries(term, getattr(args, "limit", 10))
        if entries is None:
            emit({"term": term, "error": "fojin 辭典不可用"}, args.json, ["fojin 辭典接口不可用"])
            sys.exit(1)
        if not entries:
            emit({"term": term, "error": "未找到詞條"}, args.json, [f"辭書未找到：{term}"])
            sys.exit(1)
        _emit_fojin_dict(term, entries, args)
        return
    d = None
    try:
        d = json.loads(http_get(f"{DEERPARK}/api/v1/dict/lookup/{urllib.parse.quote(term, safe='')}"))
    except Exception:
        pass
    if not d or d.get("error"):
        sug = dp_json(f"/api/v1/dict/suggest/{urllib.parse.quote(term, safe='')}")
        if isinstance(sug, list) and sug:
            term2 = sug[0]
            try:
                d = json.loads(http_get(f"{DEERPARK}/api/v1/dict/lookup/{urllib.parse.quote(term2, safe='')}"))
                term = term2
            except Exception:
                d = None
    if not d or d.get("error"):
        entries = _fojin_dict_entries(term, getattr(args, "limit", 10))
        if entries:
            _emit_fojin_dict(term, entries, args, note="deerpark 辭典不可用，以下來自 fojin 39 部辭典")
            return
        emit({"term": args.term, "error": "未找到詞條"}, args.json, [f"辭書未找到：{args.term}"])
        sys.exit(1)
    entries = [{"dict": e.get("dict"), "expl": strip_html(e.get("expl", ""))} for e in d.get("data", [])]
    res = {"term": d.get("word", term), "source": "deerpark.app（五部佛學辭典）", "entries": entries}
    lines = [f"【{res['term']}】"]
    for e in entries:
        lines.append(f"● {e['dict']}：{clip(e['expl'], 400)}")
    emit(res, args.json, lines)


def cmd_story(args):
    q = args.query.strip()
    url = f"/api/stories?search={urllib.parse.quote(q, safe='')}&limit={args.limit}"
    d = dp_json(url)
    if not d or d.get("error"):
        emit({"query": q, "error": "deerpark 不可用"}, args.json, ["deerpark 故事接口不可用"])
        sys.exit(1)
    stories = d.get("stories") or []
    res = {"query": q, "source": "deerpark.app", "total": d.get("total"), "stories": stories}
    lines = [f"佛經故事『{q}』：共 {d.get('total')} 則"]
    for s in stories:
        lines.append(f"● {s.get('title_alt') or s.get('title')}｜{s.get('category')}｜{s.get('work_title') or ''}")
        lines.append("  " + clip(strip_html(s.get("summary", "")), 160))
    emit(res, args.json, lines)


def cmd_highlight(args):
    q = args.query.strip()
    url = f"/api/highlights?search={urllib.parse.quote(q, safe='')}&limit={args.limit}"
    d = dp_json(url)
    if not d or d.get("error"):
        emit({"query": q, "error": "deerpark 不可用"}, args.json, ["deerpark 名句接口不可用"])
        sys.exit(1)
    items = d.get("highlights") or []
    res = {"query": q, "source": "deerpark.app", "total": d.get("total"), "highlights": items}
    lines = [f"精華教授『{q}』：共 {d.get('total')} 條"]
    for h in items:
        lines.append(f"● {h.get('title')}（{h.get('work_title') or ''}）")
        lines.append("  原文：" + clip(strip_html(h.get("original_text", "")), 160))
        lines.append("  解讀：" + clip(strip_html(h.get("explanation", "")), 160))
    emit(res, args.json, lines)


def cmd_cite(args):
    line = getattr(args, "line", None)
    urn = getattr(args, "urn", None)
    fmt = (getattr(args, "format", None) or "plain").lower()
    if line or urn:
        fargs = {"urn": urn} if urn else {"ref": line}
        d = fojin_call("cite", fargs)
        if d is None:
            emit({"ref": line or urn, "error": "fojin cite 不可用"}, args.json,
                 ["【提示】fojin cite 不可用（檢查引用格式：行首如 T08n0235_p0749c22，或 URN 如 fojin:cbeta/T0235.1）"])
            sys.exit(1)
        res = {k: d.get(k) for k in ("urn", "reader_url", "cbeta_id", "title", "juan",
                                     "line_ref", "cbeta_line_head", "plain", "bibtex", "ris",
                                     "csl_json", "license")}
        res["source"] = "fojin MCP（cite）"
        lines = []
        if fmt in ("plain", "all"):
            lines.append(d.get("plain", ""))
            lines.append("【URN】" + str(d.get("urn") or ""))
            lines.append("【行首】" + str(d.get("cbeta_line_head") or ""))
            lines.append("【鏈接】" + str(d.get("reader_url") or ""))
        if fmt in ("bibtex", "all"):
            lines.append(d.get("bibtex", ""))
        if fmt in ("ris", "all"):
            lines.append(d.get("ris", ""))
        if fmt in ("csl", "all"):
            lines.append(json.dumps(d.get("csl_json"), ensure_ascii=False, indent=2))
        emit(res, args.json, lines)
        return
    if not args.work:
        emit({"error": "需要經號，或 --line/--urn"}, args.json, ["請給出經號（如 T0235），或用 --line T08n0235_p0749c22 / --urn fojin:cbeta/T0235.1"])
        sys.exit(1)
    work = normalize_work_id(args.work)
    row = local_file_for_work(work)
    if row:
        res = {
            "work": work, "sid": row.get("經號"), "title": row.get("經名"),
            "byline": row.get("譯著"),
            "citation": f"《{row.get('經名')}》（CBETA {work}，{row.get('經號')}）",
            "link": f"{DEERPARK}/cbeta/{work}",
        }
        emit(res, args.json, [res["citation"], f"【譯者】{res['byline'] or '—'}", f"【鏈接】{res['link']}"])
        return
    d = dp_json(f"/api/v1/work/{urllib.parse.quote(work, safe='')}")
    if d and not d.get("error"):
        res = {
            "work": work, "title": d.get("title"), "byline": d.get("byline"),
            "citation": f"《{d.get('title')}》（CBETA {work}）",
            "link": (d.get("urls") or {}).get("read", f"{DEERPARK}/cbeta/{work}"),
        }
        emit(res, args.json, [res["citation"], f"【鏈接】{res['link']}"])
        return
    emit({"work": work, "error": "未找到"}, args.json, [f"未找到經號：{work}"])
    sys.exit(1)


def normalize_cite(cite):
    """把用戶給的引用歸一化成 fojin verify_quote 接受的 cite：
    T08n0235_p0749c22 / T08n0235 / cbeta:T0235 / t0235 -> T0235；fojin URN 原樣保留。"""
    c = (cite or "").strip()
    if not c:
        return c
    if c.startswith("fojin:"):
        return c
    m = re.match(r"^([A-Za-z]+\d+n[A-Za-z0-9]+)_p", c)
    if m:
        return sid_to_work_id(m.group(1)).upper()
    if c.startswith("cbeta:"):
        return normalize_work_id(c)
    if re.match(r"^[A-Za-z]+\d+n", c):
        return sid_to_work_id(c).upper()
    if re.match(r"^[A-Za-z]+\d+$", c):
        return c.upper()
    return c


def _split_sentences(text):
    """按換行與句末標點切句，返回 [(句子, 漢字數)]"""
    text = re.sub(r"[ \t]+", " ", text or "")
    parts = re.split(r"(?<=[。！？!?；;\n])", text)
    out = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        cjk = len(re.findall(r"[\u4e00-\u9fff]", s))
        out.append((s, cjk))
    return out


def _verify_one(sentence):
    f = fojin_call("verify_quote", {"quote": sentence}, timeout=15)
    if f is None:
        return {"sentence": sentence, "verdict": "error"}
    m = (f.get("matches") or [{}])[0] if f.get("matches") else {}
    c = f.get("closest") or {}
    v = f.get("bucket") or ("exact" if f.get("verbatim") else "absent")
    return {
        "sentence": sentence, "verdict": v, "verbatim": f.get("verbatim"),
        "similarity": f.get("similarity"),
        "citation": m.get("citation"), "title": m.get("title_zh"),
        "line_head": m.get("cbeta_line_head"),
        "closest": c.get("title_zh") if c else None,
    }


def cmd_verify_file(args):
    path = args.file
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read()
    except Exception as e:
        emit({"file": path, "error": str(e)}, args.json, [f"讀取失敗：{e}"])
        sys.exit(1)
    sents = _split_sentences(raw)
    candidates = [s for s, cjk in sents if cjk >= 4]
    skipped = len(sents) - len(candidates)
    checked = candidates[: args.max_sentences]
    if not checked:
        emit({"file": path, "error": "沒有可檢查的句子（每句需 ≥4 個漢字）"}, args.json,
             ["沒有可檢查的句子（每句需 ≥4 個漢字）"])
        sys.exit(1)
    with ThreadPoolExecutor(max_workers=min(3, len(checked))) as ex:
        results = list(ex.map(_verify_one, checked))
    counts = {"exact": 0, "near": 0, "absent": 0, "error": 0}
    for r in results:
        v = r.get("verdict")
        if v in counts:
            counts[v] += 1
        elif v == "verbatim":
            counts["exact"] += 1
        else:
            counts["absent"] += 1
    res = {
        "file": path, "sentences": len(sents), "checked": len(checked),
        "skipped_short": skipped, "truncated": len(candidates) > len(checked),
        "counts": counts, "results": results, "source": "fojin MCP（verify_quote 批量）",
    }
    lines = [f"【核驗】{path}：共 {len(sents)} 句，檢查 {len(checked)} 句"
             + (f"（跳過過短 {skipped} 句）" if skipped else "")
             + (f"；超過上限，只檢查前 {len(checked)} 句" if res["truncated"] else "")]
    lines.append(f"【匯總】逐字命中 {counts['exact']}｜近似 {counts['near']}｜未命中 {counts['absent']}"
                 + (f"｜出錯 {counts['error']}" if counts["error"] else ""))
    for r in results:
        v = r.get("verdict")
        mark = {"exact": "[命中]", "near": "[近似]", "absent": "[未命中]"}.get(v, "[出錯]")
        if v == "exact":
            lines.append(f"{mark} 「{clip(r['sentence'], 40)}」→ {r.get('citation') or r.get('title') or ''}")
        elif v == "near":
            lines.append(f"{mark} 「{clip(r['sentence'], 40)}」→ 近似（相似度 {r.get('similarity')}）"
                         + (f"《{r['title']}》" if r.get("title") else ""))
        elif v == "absent":
            lines.append(f"{mark} 「{clip(r['sentence'], 40)}」→ 藏經中未逐字命中"
                         + (f"（最接近《{r['closest']}》）" if r.get("closest") else ""))
        else:
            lines.append(f"{mark} 「{clip(r['sentence'], 40)}」→ fojin 調用失敗")
    lines.append("【說明】逐字未命中只表示 fojin 已收錄藏經中沒有這句話，不代表一定不是佛說；短句易在經中重復出現")
    emit(res, args.json, lines)


def cmd_verify(args):
    if getattr(args, "file", None):
        cmd_verify_file(args)
        return
    if not args.query:
        emit({"error": "需要句子，或用 --file 批量核驗"}, args.json, ["請給出要核驗的句子，或用 --file 核驗整篇文本"])
        sys.exit(1)
    q = args.query.strip()
    trad = to_traditional(q)
    hits = local_find(trad)
    ranked = rank_rows(hits)
    fargs = {"quote": trad}
    if args.cite:
        fargs["cite"] = normalize_cite(args.cite)
    if args.juan:
        fargs["juan"] = args.juan
    f = fojin_call("verify_quote", fargs)

    cite_line, line_matched = None, None
    if args.cite:
        ml = re.search(r"_p([0-9a-z]+)$", args.cite.strip().lower())
        if ml:
            cite_line = ml.group(1)
            if f:
                all_lines = [x.get("line_ref") for x in (f.get("matches") or []) if x.get("line_ref")]
                line_matched = cite_line in all_lines if all_lines else False

    matches = []
    if f:
        for m in (f.get("matches") or [])[: args.limit]:
            matches.append({
                "title": m.get("title_zh"), "cbeta_id": m.get("cbeta_id"),
                "juan": m.get("juan_num"), "urn": m.get("urn"),
                "line_ref": m.get("line_ref"), "line_head": m.get("cbeta_line_head"),
                "line_urn": m.get("line_urn"), "citation": m.get("citation"),
                "reader_url": m.get("reader_url"), "canon_class": m.get("canon_class"),
                "license": m.get("license"), "attribution": m.get("attribution"),
                "juan_matched": m.get("juan_matched"),
            })
    local_top = [row_brief(r) for r in ranked[:5]]
    verdict = None
    if f:
        verdict = "exact" if (f.get("verbatim") and f.get("bucket") == "exact") else (
            f.get("bucket") or ("verbatim" if f.get("verbatim") else "absent"))
    warnings = []
    if f is None:
        warnings.append("fojin 不可用，僅做本地逐字檢索（無法判斷整部藏經中是否存在、無法核對出處）")
    elif not f.get("verbatim"):
        warnings.append("fojin 全庫未逐字命中：該句不在 fojin 已收錄的藏經中（注意：不代表一定不是佛說，但通常意味着是偽托或轉述）")
    if args.cite and f and f.get("cite_matched") is False:
        warnings.append("引文為真，但與所給引用（--cite）不一致")
    sources = (["本地經庫"] if ranked else []) + (["fojin MCP（全庫核驗）"] if f else [])
    result = {
        "query": q, "traditional": trad, "verdict": verdict,
        "local": {"found": bool(ranked), "count": len(ranked), "top": local_top},
        "fojin": None if f is None else {
            "verbatim": f.get("verbatim"), "bucket": f.get("bucket"),
            "similarity": f.get("similarity"),
            "cite_resolved": f.get("cite_resolved"), "cite_matched": f.get("cite_matched"),
            "juan_matched": f.get("juan_matched"),
            "cite_line": cite_line, "line_matched": line_matched,
            "matches": matches, "closest": f.get("closest"),
            "caveats": f.get("caveats") or [],
        },
        "warnings": warnings, "sources": sources,
    }

    lines = []
    if f:
        if f.get("verbatim"):
            lines.append(f"【核驗】fojin 全庫逐字命中（{f.get('bucket')}，相似度 {f.get('similarity')}）")
        else:
            lines.append(f"【核驗】fojin 全庫未逐字命中（{f.get('bucket')}，最高相似度 {f.get('similarity')}）")
        if args.cite:
            cm = f.get("cite_matched")
            if cm is True:
                if cite_line and line_matched is False:
                    hit_lines = [x.get("line_ref") for x in (f.get("matches") or []) if x.get("line_ref")]
                    lines.append(f"【出處核對】經號/卷級一致：{args.cite}；但所給行號 {cite_line} 與命中行號不一致（命中：{'、'.join(hit_lines[:4])}）")
                    warnings.append(f"所給行號 {cite_line} 不在 fojin 的命中位置中")
                elif cite_line and line_matched is True:
                    lines.append(f"【出處核對】與所給引用一致：{args.cite}（含行號 {cite_line}）")
                else:
                    lines.append(f"【出處核對】經號/卷級與所給引用一致：{args.cite}")
            elif cm is False:
                lines.append(f"【出處核對】與所給引用不一致：{args.cite}（引文為真，但不在該出處）")
            else:
                lines.append(f"【出處核對】無法解析所給引用：{args.cite}")
    else:
        lines.append("【核驗】fojin 不可用，僅本地逐字檢索")
    if ranked:
        top = local_top[0]
        lines.append(f"【本地】{len(load_catalog())} 部經中逐字命中 {len(ranked)} 部；首選《{top['title']}》（{top['work_id']}）")
    else:
        lines.append("【本地】5039 部經中未逐字命中")
    for m in matches:
        lines.append(f"【出處】{m['citation'] or ('《' + (m['title'] or '') + '》')}")
        meta = []
        if m.get("line_head"):
            meta.append("行首 " + m["line_head"])
        if m.get("line_urn"):
            meta.append(m["line_urn"])
        if meta:
            lines.append("【定位】" + "｜".join(meta))
        if m.get("reader_url"):
            lines.append("【鏈接】" + m["reader_url"])
        lic = "｜".join(x for x in (m.get("license"), m.get("attribution")) if x)
        if lic:
            lines.append("【許可】" + lic)
    if f and not f.get("verbatim") and f.get("closest"):
        c = f["closest"]
        lines.append(f"【最接近】《{c.get('title_zh') or ''}》（{c.get('cbeta_id') or c.get('urn') or ''}，相似度 {c.get('similarity')}）")
        if c.get("window_normalised"):
            lines.append("  「" + c["window_normalised"] + "」")
        if c.get("reader_url"):
            lines.append("  " + c["reader_url"])
    if f and len(f.get("matches") or []) > len(matches):
        lines.append(f"【提示】fojin 共命中 {len(f.get('matches') or [])} 處，以上顯示 {len(matches)} 處")
    for c in ((f or {}).get("caveats") or [])[:2]:
        lines.append("【說明】" + clip(strip_html(c), 220))
    for w in warnings:
        lines.append("【提示】" + w)
    lines.append("【來源】" + (" · ".join(sources) if sources else "無"))
    emit(result, args.json, lines)


def cmd_parallels(args):
    work = normalize_work_id(args.work)
    juan = args.juan
    urn = f"fojin:cbeta/{work}.{juan}"
    r = fojin_call("resolve_urn", {"urn": urn})
    if r is None:
        emit({"work": work, "juan": juan, "urn": urn, "error": "fojin 不可用"},
             args.json, ["【提示】fojin 不可用，無法查詢跨藏平行文"])
        sys.exit(1)
    if not r.get("exists"):
        msg = "fojin 未收錄該經/卷（可先用 title 確認經號，或檢查卷號）"
        emit({"work": work, "juan": juan, "urn": urn, "error": msg}, args.json, [f"【提示】{msg}：{urn}"])
        sys.exit(1)
    par = fojin_call("get_parallels", {"text_id": r["text_id"], "juan_num": juan})
    if par is None:
        emit({"work": work, "juan": juan, "urn": urn, "error": "fojin 平行文接口不可用"}, args.json,
             ["【提示】fojin 平行文接口不可用"])
        sys.exit(1)
    raw = par.get("parallels") or []
    items = []
    for p in raw[: args.limit]:
        items.append({
            "lang": p.get("lang"), "title": p.get("title"),
            "text": clip(strip_html(p.get("text") or ""), 600),
            "confidence": p.get("confidence"), "source": p.get("source"),
            "urn": p.get("urn"), "reader_ref": p.get("reader_ref"),
        })
    src = par.get("source") or {}
    row = local_file_for_work(work)
    label = f"《{row['經名']}》（{work}）" if row else f"《{work}》"
    result = {
        "work": work, "juan": juan, "urn": urn, "text_id": r["text_id"],
        "title": row.get("經名") if row else None,
        "reader_url": r.get("reader_url_absolute"),
        "total_chunks": src.get("total_chunks"),
        "chunks_with_parallels": src.get("chunks_with_parallels"),
        "count": len(raw), "parallels": items,
        "source": "fojin MCP（get_parallels）",
    }
    lines = [
        f"{label}卷{juan} 跨藏平行文（fojin）：{src.get('chunks_with_parallels', 0)}/{src.get('total_chunks', 0)} 段有對齊，共 {len(raw)} 條",
        "【閱讀】" + (r.get("reader_url_absolute") or ""),
    ]
    if not raw:
        lines.append("【提示】該卷暫無可用的跨藏平行對齊。fojin 目前覆蓋：心經、維摩詰、法華↔Toh 113/259、小品般若↔Toh 11、阿含↔尼柯耶、法句經等")
    for it in items:
        lang = it.get("lang") or "?"
        lines.append("")
        lines.append(f"● [{lang}] {it.get('title') or ''}" + (f"｜置信度 {it['confidence']}" if it.get("confidence") is not None else ""))
        if it.get("text"):
            lines.append("  " + clip(it["text"], 260))
        if it.get("urn"):
            lines.append("  " + it["urn"])
    if len(raw) > len(items):
        lines.append("")
        lines.append(f"【提示】共 {len(raw)} 條，以上顯示 {len(items)} 條（--limit 調整）")
    emit(result, args.json, lines)


def cmd_commentaries(args):
    q = args.query.strip()
    trad = to_traditional(q)
    d = fojin_call("commentaries", {"quote": trad, "limit": args.limit})
    if d is None:
        emit({"query": q, "error": "fojin 注疏接口不可用"}, args.json, ["【提示】fojin 注疏接口不可用"])
        sys.exit(1)
    comms = []
    for c in d.get("commentaries") or []:
        comms.append({
            "work": c.get("work"), "title": c.get("title"), "tier": c.get("tier"),
            "note": strip_html(c.get("note") or ""), "anchor": c.get("anchor"),
            "base_line": c.get("base_line"), "on_selection": c.get("on_selection"),
            "same_as": c.get("same_as"), "urn": c.get("urn"), "reader_url": c.get("reader_url"),
        })
    result = {
        "query": q, "traditional": trad, "matched": d.get("matched"),
        "base_work": d.get("base_work"), "base_title": d.get("base_title"),
        "base_urn": d.get("base_urn"), "base_reader_url": d.get("base_reader_url"),
        "passage": clip(strip_html(d.get("passage") or ""), 400),
        "line_from": d.get("line_from"), "line_to": d.get("line_to"),
        "total": d.get("total"), "truncated": d.get("truncated"),
        "available_sutras": d.get("available_sutras") or [],
        "commentaries": comms, "caveats": d.get("caveats") or [],
        "source": "fojin MCP（commentaries）",
    }
    lines = []
    if not d.get("matched"):
        lines.append(f"【經注】fojin 已裝載經注數據的經中未找到這句：{q}")
        for c in (d.get("caveats") or []):
            lines.append("【說明】" + clip(strip_html(c), 220))
        av = d.get("available_sutras") or []
        if av:
            lines.append("【現有經注數據】" + "；".join(
                f"《{a.get('base_title')}》（{a.get('base_work')}）{a.get('commentary_count')} 家" for a in av))
        lines.append("【提示】「fojin 沒有數據」不等於「歷代無人注過」；引文有異文也會匹配不到")
        emit(result, args.json, lines)
        return
    lines.append(f"【經文】{result['passage']}")
    lines.append(f"【出處】《{result['base_title']}》（{result['base_work']}）{result['base_urn'] or ''}")
    if result["line_from"]:
        lines.append(f"【行號】{result['line_from']} – {result['line_to'] or ''}")
    if result["base_reader_url"]:
        lines.append("【鏈接】" + result["base_reader_url"])
    total = result["total"] if result["total"] is not None else len(comms)
    lines.append(f"【注家】共 {total} 家，顯示 {len(comms)} 家" + ("（已截斷）" if result["truncated"] else ""))
    for c in comms:
        tier = f"[{c['tier']}]" if c.get("tier") else ""
        lines.append("")
        lines.append(f"● 《{c['title']}》（{c['work']}）{tier}" + ("（同書異版）" if c.get("same_as") else ""))
        lines.append("  " + clip(c["note"], 300))
        if c.get("anchor"):
            lines.append(f"  錨點 {c['anchor']}")
        if c.get("reader_url"):
            lines.append("  " + c["reader_url"])
    lines.append("")
    lines.append("【邊界】fojin 經注對齊覆蓋不完整（一部注疏約有一半未被對齊），未出現的注家只表示數據裡沒有；tier 是對齊質檢檔次，不代表注疏水平；注文不是經文")
    emit(result, args.json, lines)


def cmd_entity(args):
    q = args.query.strip()
    d = fojin_call("lookup_entity", {"query": q, "limit": args.limit})
    if d is None:
        emit({"query": q, "error": "fojin 知識圖譜接口不可用"}, args.json, ["【提示】fojin 知識圖譜接口不可用"])
        sys.exit(1)
    ents = d.get("entities") or []
    result = {"query": q, "source": "fojin MCP（lookup_entity）", "count": len(ents), "entities": ents}
    lines = [f"知識圖譜『{q}』：{len(ents)} 個實體（fojin）"]
    for e in ents:
        names = " / ".join(x for x in (e.get("name_zh"), e.get("name_sa"), e.get("name_pi"), e.get("name_bo"), e.get("name_en")) if x)
        lines.append("")
        lines.append(f"● {names}（{e.get('entity_type')}）" + (f"｜{e.get('description')}" if e.get("description") else ""))
        extra = []
        if e.get("relation_count"):
            extra.append(f"關系 {e['relation_count']} 條")
        if e.get("text_id"):
            extra.append(f"text_id {e['text_id']}")
        props = e.get("properties") or {}
        if props.get("cbeta_id"):
            extra.append("CBETA " + str(props["cbeta_id"]))
        if extra:
            lines.append("  " + "｜".join(extra))
    emit(result, args.json, lines)


def cmd_doctor(args):
    checks = []
    rows = load_catalog() if os.path.isfile(CATALOG) else []
    checks.append(("本地经库 catalog.tsv", os.path.isfile(CATALOG), f"{len(rows)} 部"))
    n_txt = sum(len(fs) for _, _, fs in os.walk(TXT_DIR)) if os.path.isdir(TXT_DIR) else 0
    checks.append(("本地经文目录 经文/", n_txt > 0, f"{n_txt} 個文件"))
    gaiji = os.path.join(LIB, "工具", "cbeta_gaiji", "cbeta_gaiji.csv")
    checks.append(("生僻字对照表", os.path.isfile(gaiji), gaiji))
    try:
        import requests  # noqa
        import aiohttp  # noqa
        checks.append(("Python 依賴 requests/aiohttp", True, "ok"))
    except Exception as e:
        checks.append(("Python 依賴 requests/aiohttp", False, str(e)))
    d = dp_json("/api/search/title?q=%E5%BF%83%E7%B6%93&limit=1")
    checks.append(("deerpark.app", bool(d and d.get("results")), "在線" if d else "不可達（將切換到本地）"))
    api = cbeta()
    ok, info = False, "不可用（將切換到本地引用）"
    if api:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                h = api.health()
            ok = bool(h)
            info = "在線" if ok else "異常"
        except Exception as e:
            info = f"異常: {e}"
    checks.append(("CBETA API", ok, info))
    fj = fojin_call("resolve_urn", {"urn": "fojin:cbeta/T0251.1"}, timeout=10)
    checks.append(("fojin MCP (mcp.fojin.ai)", bool(fj and fj.get("exists")),
                   "在線" if (fj and fj.get("exists")) else "不可達（verify/parallels/commentaries/entity 不可用）"))
    n_cache = sum(len(fs) for _, _, fs in os.walk(FOJIN_CACHE_DIR)) if os.path.isdir(FOJIN_CACHE_DIR) else 0
    checks.append(("fojin 本地緩存", True, f"{n_cache} 條 · {FOJIN_CACHE_DIR}（TTL {FOJIN_CACHE_TTL // 86400} 天）"))
    lines = ["fodian 環境自檢："]
    for name, ok, info in checks:
        lines.append(f"  [{'OK' if ok else 'FAIL'}] {name}：{info}")
    res = {"version": VERSION, "checks": [{"name": n, "ok": o, "info": i} for n, o, i in checks]}
    emit(res, args.json, lines)


# ────────────────────────── 考證輔助源 ──────────────────────────

def _html_plain(html, spacer=" "):
    """去 HTML 標籤與樣式，保留可引用的文字（不擅自改字）。"""
    import html as _html
    s = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<head[\s\S]*?</head>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", spacer, s)
    s = _html.unescape(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return s


def _web_cache_get(tool, key, ttl=30 * 86400):
    p = os.path.join(FOJIN_CACHE_DIR, tool, key[:2], key + ".html")
    if not _NO_CACHE and os.path.isfile(p) and time.time() - os.path.getmtime(p) < ttl:
        try:
            with open(p, encoding="utf-8") as f:
                return f.read()
        except OSError:
            pass
    return None


def _web_cache_put(tool, key, content):
    p = os.path.join(FOJIN_CACHE_DIR, tool, key[:2], key + ".html")
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
    except OSError:
        pass


def _revision_detail(url, timeout=15):
    """解析 CBETA 校訂考證單筆明細頁。"""
    raw = http_get(url, timeout=timeout, headers=BROWSER_HEADERS)
    rec = {"url": url}
    for table in re.findall(r"<table[\s\S]*?</table>", raw, flags=re.I):
        if "<td>編號</td>" not in table:
            continue
        for row in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", table, flags=re.I):
            cells = re.findall(r"<td[^>]*>([\s\S]*?)</td>", row, flags=re.I)
            if len(cells) >= 2:
                k = _html_plain(cells[0]).strip()
                v = _html_plain(cells[1], spacer="").strip()
                if k:
                    rec[k] = v
    return rec if "編號" in rec else None


def cmd_revision(args):
    """CBETA 校訂考證資料庫：查行首 / 編號 / 修訂字詞。"""
    import html as _html
    target = args.query or ""
    only_id = args.id or (target if re.fullmatch(r"\d+", target) else None)
    qtext = args.query_text
    linehead = target if re.match(r"^[A-Z]\d+n\d+_p\d+[abc]\d+", target) else None
    records = []
    try:
        if only_id:
            rec = _revision_detail(REVISION_DB + "?id=" + only_id)
            if rec:
                records.append(rec)
        elif linehead:
            raw = http_get(REVISION_DB, timeout=15, headers=BROWSER_HEADERS,
                           data={"linehead": linehead, "submit": "搜尋"})
            ids = []
            for m in re.finditer(r"<tr><td>編號</td><td>(\d+)</td></tr>", raw):
                if m.group(1) not in ids:
                    ids.append(m.group(1))
            for rid in ids[:args.limit]:
                rec = _revision_detail(REVISION_DB + "?id=" + rid)
                if rec:
                    records.append(rec)
        else:
            term = qtext or target
            if not term:
                emit({"error": "請給行首、編號或 --query 關鍵詞"}, args.json)
                return
            raw = http_get(REVISION_DB, timeout=15, headers=BROWSER_HEADERS,
                           data={"qt": term, "submit": "搜尋"})
            ids = []
            for m in re.finditer(r"\?id=(\d+)", raw):
                if m.group(1) not in ids:
                    ids.append(m.group(1))
            for rid in ids[:min(args.limit, 5)]:
                rec = _revision_detail(REVISION_DB + "?id=" + rid)
                if rec:
                    records.append(rec)
    except Exception as e:
        _err(f"revisiondb unreachable: {e}")
        emit({"error": "CBETA 校訂考證資料庫連線失敗", "detail": str(e), "source": "CBETA 校訂考證資料庫"}, args.json)
        return

    if not records:
        emit({"source": "CBETA 校訂考證資料庫", "count": 0, "records": [],
              "note": "查無校訂紀錄（不代表原文無異文）"}, args.json)
        return

    if args.json:
        emit({"source": "CBETA 校訂考證資料庫", "count": len(records), "records": records,
              "note": "「修訂前」為 historical 讀法，引用現行 CBETA 正文時以「修訂後」為準"}, args.json)
        return

    lines = ["【CBETA 校訂考證資料庫】"]
    for r in records:
        lines.append(f"● 編號 {r.get('編號', '?')}｜行首範圍 {r.get('行首範圍', '?')}")
        for k in ("修訂前", "修訂後", "依據", "類型", "討論與考證", "提出者", "完成日期"):
            if r.get(k):
                lines.append(f"  {k}：{r[k]}")
        lines.append(f"  連結：{r.get('url', '')}")
    lines.append("【注意】「修訂前」僅供異文比對，不可當作現行 CBETA 正文引用。")
    print("\n".join(lines))


def _authority_blocks(raw):
    """解析 DILA 佛經目錄規範資料庫的 HTML 為結構化區塊。"""
    txt = _html_plain(raw, spacer=" ")
    txt = re.sub(r"\s+", " ", txt)
    blocks = []
    parts = re.split(r"(?=規範碼：)", txt)
    for part in parts:
        m = re.search(r"規範碼：\s*([A-Z]{2}\d+)", part)
        if not m:
            continue
        b = {"規範碼": m.group(1)}
        # 以已知欄位切分，避免跨欄誤併
        keys = ["CBETA 經號", "藏別", "經名", "部類", "卷數", "CBETA 收錄狀態",
                "字數", "閱讀全文", "作譯者", "作品完成時間", "作譯者歸屬研究資訊 (CBC@)",
                "作譯者歸屬研究資訊", "相關經典", "其他參考資料", "梵文經名", "藏文經名",
                "韓文經名", "底本與校對本", "翻譯概況", "其他目錄", "千字文首"]
        for i, k in enumerate(keys):
            mm = re.search(re.escape(k) + r"：(.*?)(?=" + "|".join(re.escape(x) + r"：" for x in keys[i + 1:]) + r"|$)", part)
            if mm:
                b[k] = re.sub(r"\s+", " ", mm.group(1)).strip()
        # 該庫部分欄位無冒號，藏於「其他參考資料」內
        extra = b.get("其他參考資料", "")
        for label, nxt in [("梵文經名", "藏文經名"), ("藏文經名", "韓文經名"),
                           ("底本與校對本", "高麗藏經目錄")]:
            mm = re.search(re.escape(label) + r"\s+(.*?)(?=" + re.escape(nxt) + r"|$)", extra)
            if mm and not b.get(label):
                b[label] = re.sub(r"\s+", " ", mm.group(1)).strip()
        blocks.append(b)
    return blocks


def cmd_catalog(args):
    """DILA 佛經目錄規範資料庫 ＋ 歷代目錄著錄（同本異譯/譯者/梵藏經名）。"""
    q = args.query.strip()
    if not q:
        emit({"error": "請給經號（如 T0250）、規範碼（CA0002270）或經名"}, args.json)
        return
    wid = normalize_work_id(q) if re.fullmatch(r"[A-Z]\d*n?\d+|cbeta:[A-Z]\d+", q, re.I) else None
    is_code = bool(re.fullmatch(r"CA\d+", q, re.I))
    title = None
    if wid:
        load_catalog()
        row = _BY_WORK.get(wid)
        if row:
            title = row.get("經名") or row.get("title")
    param = "code=" + urllib.parse.quote(q.upper()) if is_code else "title=" + urllib.parse.quote(title or q)
    url = AUTHORITY_DB + "?" + param
    blocks = []
    net_error = None
    try:
        raw = http_get(url, timeout=15, headers=BROWSER_HEADERS)
        blocks = _authority_blocks(raw)
    except Exception as e:
        _err(f"authority.dila.edu.tw unreachable: {e}")
        net_error = {"error": "佛經目錄規範資料庫連線失敗", "detail": str(e)}

    if wid and blocks:
        matched = [b for b in blocks if wid in (b.get("CBETA 經號") or "")]
        if matched:
            blocks = matched

    # 本地歷代目錄 / 音義 / 校勘著錄
    catalogs = []
    if args.catalogs:
        needle = title or q
        load_catalog()
        for work_id, work_name in CATALOG_WORKS.items():
            hits = local_find(needle, timeout=8)
            hits = [p for p in hits if (_BY_PATH.get(p) or {}).get("_work") == work_id]
            if hits:
                catalogs.append({
                    "work_id": work_id, "title": work_name,
                    "link": f"https://deerpark.app/cbeta/{work_id}",
                    "snippet": make_snippet(hits[0], needle, ctx=70),
                })

    out = {"source": "DILA 佛經目錄規範資料庫", "url": url,
           "count": len(blocks[:args.limit]), "records": blocks[:args.limit]}
    if net_error:
        out.update(net_error)
    if args.catalogs:
        out["catalogs"] = catalogs
        out["catalogs_note"] = "歷代目錄著錄為目錄文獻，非經文；同本異譯判斷以著錄原文為準"
    if args.json:
        emit(out, args.json)
        return

    lines = ["【DILA 佛經目錄規範資料庫】"]
    if net_error:
        lines.append(f"  [warn] {net_error['error']}（本地目錄著錄仍可查）")
    if not blocks:
        lines.append("  查無符合的規範記錄（可改查 CBETA 經號或簡繁經名）")
    for b in blocks[:args.limit]:
        lines.append(f"● {b.get('經名', q)}｜規範碼 {b['規範碼']}")
        for k in ("CBETA 經號", "藏別", "作譯者", "作品完成時間", "梵文經名", "藏文經名",
                  "底本與校對本", "作譯者歸屬研究資訊 (CBC@)", "作譯者歸屬研究資訊", "相關經典"):
            if b.get(k):
                lines.append(f"  {k}：{b[k]}")
        lines.append(f"  連結：{AUTHORITY_DB}?code={b['規範碼']}")
    if args.catalogs:
        lines.append("\n【歷代目錄／音義／校勘著錄（本地經庫）】")
        if not catalogs:
            lines.append("  本地歷代目錄文獻未逐字命中此經名")
        for c in catalogs:
            lines.append(f"● 《{c['title']}》(CBETA {c['work_id']})｜{c['link']}")
            lines.append(f"  {c['snippet']}")
    print("\n".join(lines))


def _gretil_body(raw, anchor):
    """從 GRETIL HTML 中截出正文（略去 header / 轉寫說明）。"""
    s = re.sub(r"<head[\s\S]*?</head>", " ", raw, flags=re.I)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s, flags=re.I)
    pos = s.find(anchor)
    if pos < 0:
        pos = s.find(anchor.replace("ā", "a").replace("ī", "i").replace("ṃ", "m"))
    if pos < 0:
        pos = 0
    txt = _html_plain(s[pos:], spacer=" ")
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def cmd_sanskrit(args):
    """GRETIL 梵文校本（保留原語言 IAST，不擅自翻譯）。"""
    if args.list:
        lines = ["【GRETIL 梵文校本 registry】"]
        for k, editions in SANSKRIT_TEXTS.items():
            for i, (desc, path, _) in enumerate(editions):
                lines.append(f"  {k} / {i + 1}：{desc}｜{GRETIL_BASE + path}")
        emit({"texts": SANSKRIT_TEXTS}, args.json) if args.json else print("\n".join(lines))
        return

    if args.url:
        url = args.url
        desc = "自訂 GRETIL URL"
        anchor = ""
    else:
        editions = SANSKRIT_TEXTS.get(args.text)
        if not editions:
            emit({"error": f"未知梵文文本 key：{args.text}", "available": list(SANSKRIT_TEXTS)}, args.json)
            return
        idx = 0
        if args.edition in ("std", "1"):
            idx = 0
        elif args.edition in ("vaidya-short", "2"):
            idx = 1
        elif args.edition in ("vaidya-long", "3"):
            idx = 2
        desc, path, anchor = editions[idx]
        url = GRETIL_BASE + path

    key = hashlib.sha1(url.encode("utf-8")).hexdigest()
    raw = _web_cache_get("gretil", key)
    if raw is None:
        try:
            raw = http_get(url, timeout=15, headers=BROWSER_HEADERS)
            _web_cache_put("gretil", key, raw)
        except Exception as e:
            _err(f"GRETIL unreachable: {e}")
            emit({"error": "GRETIL 梵文校本連線失敗", "detail": str(e), "url": url}, args.json)
            return

    body = _gretil_body(raw, anchor)
    if args.grep:
        pat = re.compile(args.grep, re.I)
        matches = [ln.strip() for ln in body.splitlines() if pat.search(ln)]
        shown = "\n".join(matches[:args.limit])
    else:
        matches = None
        shown = body[:args.max_chars] + ("…" if len(body) > args.max_chars else "")

    if args.json:
        emit({"source": "GRETIL", "edition": desc, "url": url, "text": shown,
              "matches": matches, "license": "CC BY-NC-SA 4.0",
              "note": "梵文校本保留原語言 IAST；不同校本異文需註明版本"}, args.json)
        return

    print(f"【梵文校本】{desc}｜{url}")
    print("【原文·梵文（IAST）】")
    print(shown)
    print("【版本提示】梵文寫本與校本異文甚多，引用時須註明校本；本輸出為原語言，非漢譯。")


# ────────────────────────── 入口 ──────────────────────────

def build_parser():
    p = argparse.ArgumentParser(prog="fodian.py", description="佛典統一檢索（本地經庫 + CBETA API + deerpark + fojin）")
    p.add_argument("--version", action="version", version=f"fodian {VERSION}")
    p.add_argument("--no-cache", action="store_true", help="忽略 fojin 本地緩存（也可設 FODIAN_NO_CACHE=1）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, json_flag=True):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(func=fn)
        if json_flag:
            sp.add_argument("--json", action="store_true", help="輸出 JSON")
        return sp

    sp = add("source", cmd_source, "查一句話/一句經文的出處（默認：本地精確 + CBETA 頁碼 + deerpark 鏈接）")
    sp.add_argument("query")

    sp = add("search", cmd_search, "本地經庫全文檢索（--fojin 同時做 fojin 全庫語義檢索）")
    sp.add_argument("query")
    sp.add_argument("--canon", default=None, help="限定部類，如 T、X、J")
    sp.add_argument("--limit", type=int, default=8)
    sp.add_argument("--context", type=int, default=50, help="上下文摘錄字數")
    sp.add_argument("--fojin", action="store_true", help="同時查詢 fojin 語義檢索（在線）")

    sp = add("read", cmd_read, "讀取經文（優先 deerpark Markdown，離線切換到本地）")
    sp.add_argument("work")
    sp.add_argument("--juan", type=int, default=1)
    sp.add_argument("--max-chars", type=int, default=12000)

    sp = add("info", cmd_info, "一部經的元數據與 AI 導讀（含逐卷導讀）")
    sp.add_argument("work")
    sp.add_argument("--juan", type=int, default=None, help="只看指定卷的逐卷導讀")
    sp.add_argument("--limit", type=int, default=20, help="逐卷導讀最多呈現幾篇（默認 20）")

    sp = add("title", cmd_title, "按經題/別名/譯者搜經號")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=10)

    sp = add("toc", cmd_toc, "查看目錄（品/卷）")
    sp.add_argument("work")
    sp.add_argument("--limit", type=int, default=60)

    sp = add("dict", cmd_dict, "查佛學名相（默認 deerpark 五部辭典；--fojin 用 fojin 39 部辭典）")
    sp.add_argument("term")
    sp.add_argument("--fojin", action="store_true", help="查詢 fojin 39 部辭典（在線）")
    sp.add_argument("--limit", type=int, default=10)

    sp = add("story", cmd_story, "找佛經故事")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=5)

    sp = add("highlight", cmd_highlight, "找精華教授/名句")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=5)

    sp = add("cite", cmd_cite, "生成標準引用（經號；--line/--urn 走 fojin 給出行首/URN/BibTeX/RIS/CSL）")
    sp.add_argument("work", nargs="?", default=None)
    sp.add_argument("--line", default=None, help="CBETA 行首，如 T08n0235_p0749c22（fojin）")
    sp.add_argument("--urn", default=None, help="fojin URN，如 fojin:cbeta/T0235.1#p0749c22")
    sp.add_argument("--format", default="plain", choices=["plain", "bibtex", "ris", "csl", "all"],
                    help="配合 --line/--urn 使用的輸出格式")

    sp = add("verify", cmd_verify, "核驗引文真偽與出處（fojin 全庫逐字 + 本地經庫；可核對所給引用或整篇文本）")
    sp.add_argument("query", nargs="?", default=None)
    sp.add_argument("--cite", default=None, help="要核對的引用：CBETA 經號（T0235）或行首（T08n0235_p0749c22）或 fojin URN")
    sp.add_argument("--juan", type=int, default=None, help="要核對的卷號")
    sp.add_argument("--limit", type=int, default=5, help="最多顯示幾處命中")
    sp.add_argument("--file", default=None, help="批量核驗文本文件：逐句檢查是否在藏經中（默認最多 40 句）")
    sp.add_argument("--max-sentences", type=int, default=40, help="--file 模式最多檢查的句數")

    sp = add("parallels", cmd_parallels, "查某部經某卷的跨藏平行文（漢↔巴↔藏，fojin）")
    sp.add_argument("work")
    sp.add_argument("--juan", type=int, default=1)
    sp.add_argument("--limit", type=int, default=10)

    sp = add("commentaries", cmd_commentaries, "查歷代注家對某句經文的注疏（fojin 經注對讀）")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=8)

    sp = add("entity", cmd_entity, "查知識圖譜實體（人物/寺院/經典/宗派，fojin）")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=8)

    sp = add("revision", cmd_revision, "查 CBETA 校訂考證資料庫（行首 / 編號 / 修訂字詞）")
    sp.add_argument("query", nargs="?", default=None, help="CBETA 行首（T08n0251_p0848c22）或校訂編號（36820）")
    sp.add_argument("--id", default=None, help="校訂編號")
    sp.add_argument("--query-text", default=None, help="依修訂前後文字/字詞查詢")
    sp.add_argument("--limit", type=int, default=8)

    sp = add("catalog", cmd_catalog, "查 DILA 佛經目錄規範（譯者/年代/相關經典/梵藏經名）與歷代目錄著錄")
    sp.add_argument("query", help="CBETA 經號（T0250）、規範碼（CA0002270）或經名")
    sp.add_argument("--catalogs", action="store_true", help="同時查本地歷代目錄/音義/校勘著錄")
    sp.add_argument("--limit", type=int, default=5)

    sp = add("sanskrit", cmd_sanskrit, "查 GRETIL 梵文校本（保留 IAST 原語言，可指定版本或 --grep）")
    sp.add_argument("text", nargs="?", default="heart", help="文本 key（默認 heart = 心經）")
    sp.add_argument("--edition", default="std",
                    help="版本：std / vaidya-short / vaidya-long，或 1 / 2 / 3")
    sp.add_argument("--url", default=None, help="直接指定 GRETIL 文本 URL")
    sp.add_argument("--grep", default=None, help="只顯示含此字串/正則的行")
    sp.add_argument("--max-chars", type=int, default=6000)
    sp.add_argument("--limit", type=int, default=10, help="--grep 時最多顯示行數")
    sp.add_argument("--list", action="store_true", help="列出內建梵文校本")

    add("doctor", cmd_doctor, "環境自檢（本地庫 / 依賴 / 在線後端）", json_flag=True)
    return p


def main():
    global _NO_CACHE
    args = build_parser().parse_args()
    if getattr(args, "no_cache", False):
        _NO_CACHE = True
    args.func(args)


if __name__ == "__main__":
    main()
