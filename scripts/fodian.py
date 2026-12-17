#!/usr/bin/env python3
"""fodian — 佛典统一检索 CLI

三层后端，自动降级：
  1. 本地经库 (~/佛经库, CBETA XML P5, 5039 部) —— 离线逐字精确检索
  2. CBETA API (cbdata.dila.edu.tw)          —— 学术引用（册/页/栏/行）
  3. deerpark.app 公开 API                    —— 经题/元数据/导读/辞典/故事/全文

用法见 `fodian.py --help` 或各子命令 `--help`。
"""
import argparse
import contextlib
import csv
import io
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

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

COMMENTARY_WORDS = ("疏", "註", "注", "論", "義", "記", "解", "釋", "鈔", "科", "講", "述", "纂", "頌", "贊")

_CATALOG_ROWS = None
_BY_PATH = None
_BY_WORK = None


def _err(msg):
    print(f"[warn] {msg}", file=sys.stderr)


# ────────────────────────── 本地经库 ──────────────────────────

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
    """接受 T0235 / T08n0235 / cbeta:T0235 / t0235，统一成 T0235"""
    w = (work or "").strip()
    if w.startswith("cbeta:"):
        w = w.split(":", 1)[1]
    w = w.upper()
    m = re.match(r"^([A-Z]+)\d+N(.+)$", w)
    if m:
        w = m.group(1) + m.group(2)
    return w


def local_find(phrase, canon=None, timeout=90):
    """本地 grep 逐字检索，返回命中文件路径列表"""
    if not phrase or not os.path.isdir(TXT_DIR):
        return []
    root = os.path.join(TXT_DIR, canon) if canon else TXT_DIR
    if not os.path.isdir(root):
        return []
    try:
        r = subprocess.run(
            ["grep", "-rFl", "--include=*.txt", "-e", phrase, root],
            capture_output=True, text=True, timeout=timeout,
        )
        return [ln for ln in r.stdout.splitlines() if ln.strip()]
    except Exception as e:
        _err(f"local grep failed: {e}")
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
    """把命中路径映射为 catalog 行并按『原始经文优先』排序"""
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


# ────────────────────────── 在线后端 ──────────────────────────

def http_get(url, timeout=DEERPARK_TIMEOUT):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "fodian-skill/1.0",
            "Accept": "application/json, text/markdown;q=0.9, text/plain;q=0.8, */*;q=0.5",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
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


def to_traditional(text):
    """本地简→繁表（离线、快）；表不可用时退回 CBETA sc2tc 在线转换"""
    m = _load_s2t()
    if m:
        out = "".join(m.get(ch, ch) for ch in text)
        return out
    api = cbeta()
    if not api:
        return text
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            out = api.sc2tc(text)
        return (out or text).strip()
    except Exception:
        return text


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


# ────────────────────────── 输出辅助 ──────────────────────────

def emit(obj, as_json, lines):
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print("\n".join(lines))


def strip_html(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", s).strip()


def clip(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n] + f"…（截断，共 {len(s)} 字）"


# ────────────────────────── 子命令 ──────────────────────────

def cmd_source(args):
    q = args.query.strip()
    trad = to_traditional(q)
    variants = [trad] if trad == q else [trad, q]
    used, hits = trad, []
    for v in variants:
        hits = local_find(v)
        if hits:
            used = v
            break
    ranked = rank_rows(hits)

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
            "snippet": make_snippet(row["_path"], used, ctx=70) if row else "",
            "verified_local": bool(row),
        }
        if not row:
            warnings.append("CBETA 定位到此经，但本地经库未找到对应文件")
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
            "snippet": make_snippet(r["_path"], used, ctx=70),
            "verified_local": True,
        }
        warnings.append("CBETA 在线校验不可用，出处由本地经库给出（无册页栏行页码）")
    else:
        # 本地未命中，最后尝试 deerpark 全文检索
        term = urllib.parse.quote(used, safe="")
        res = dp_json(f"/api/v1/fts/works/{term}?limit=5")
        works = (res or {}).get("works") or []
        if works:
            w = works[0]
            primary = {
                "work_id": w.get("id", ""),
                "sid": "",
                "title": w.get("title", ""),
                "byline": w.get("byline", ""),
                "citation": f"《{w.get('title', '')}》（CBETA {w.get('id', '')}）",
                "lb": "",
                "link": f"{DEERPARK}/cbeta/{w.get('id', '')}",
                "local_file": None,
                "snippet": "",
                "verified_local": False,
            }
            warnings.append("本地经库未逐字命中，结果来自 deerpark 全文检索（请核对原文）")
        else:
            warnings.append("未找到出处")

    others = [row_brief(r) for r in ranked[:6] if not primary or r["_work"] != primary["work_id"]]
    sources = []
    if ranked:
        sources.append(f"本地经库（{LIB}，CBETA XML P5，{len(load_catalog())} 部）")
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
        lines.append("【原文】" + (primary["snippet"] or "（无本地原文片段）"))
        lines.append("【出处】" + (primary["citation"] or f"《{primary['title']}》"))
        if primary.get("byline"):
            lines.append("【译者】" + primary["byline"])
        lines.append("【链接】" + primary["link"])
        if ranked:
            lines.append(f"【其他命中】本地经库共 {len(ranked)} 部含此句" + (
                "，如：" + "、".join(f"《{o['title']}》（{o['work_id']}）" for o in others[:4]) if others else ""))
    for w in warnings:
        lines.append("【提示】" + w)
    lines.append("【来源】" + (" · ".join(sources) if sources else "无"))
    emit(result, args.json, lines)


def cmd_search(args):
    q = args.query.strip()
    trad = to_traditional(q)
    used = q
    hits = []
    for v in ([trad] if trad == q else [trad, q]):
        hits = local_find(v, canon=args.canon)
        if hits:
            used = v
            break
    ranked = rank_rows(hits)
    if args.limit:
        ranked = ranked[: args.limit]
    items = []
    for r in ranked:
        b = row_brief(r)
        b["snippet"] = make_snippet(r["_path"], used, ctx=args.context)
        items.append(b)
    result = {"query": q, "traditional": used, "canon": args.canon, "count": len(ranked), "results": items}
    lines = [f"『{used}』本地经库命中 {len(ranked)} 部" + (f"（部类 {args.canon}）" if args.canon else "")]
    for it in items:
        lines.append("")
        lines.append(f"《{it['title']}》（{it['sid']}，{it['canon']}）{('｜' + it['byline']) if it['byline'] else ''}")
        if it["snippet"]:
            lines.append("  " + it["snippet"])
        lines.append("  " + it["link"])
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
            src = f"本地经库（{row['_path']}）"
    if not text:
        emit({"work": work, "error": "未找到经文（本地与在线均无）"}, args.json, [f"未找到经文：{work}"])
        sys.exit(1)
    full_len = len(text)
    out = clip(text, args.max_chars)
    result = {
        "work": work, "juan": juan, "source": src, "chars": full_len,
        "link": f"{DEERPARK}/cbeta/{work}/{juan}", "text": out,
    }
    lines = [f"【来源】{src}｜【阅读】{result['link']}", "─" * 20, out]
    emit(result, args.json, lines)


def cmd_info(args):
    work = normalize_work_id(args.work)
    d = dp_json(f"/api/v1/work/{urllib.parse.quote(work, safe='')}")
    if d and not d.get("error"):
        res = {
            "work": work, "source": "deerpark.app",
            "title": d.get("title"), "alias": d.get("alias"), "byline": d.get("byline"),
            "canon": d.get("canonName"), "category": d.get("category"),
            "juans": d.get("juans") or d.get("juans_count"),
            "chars": d.get("chars"), "hosted": d.get("hosted", True),
            "summary": d.get("summary"),
            "link": (d.get("urls") or {}).get("read", f"{DEERPARK}/cbeta/{work}"),
        }
        lines = [
            f"《{res['title']}》" + (f"（别名：{res['alias']}）" if res.get("alias") else ""),
            f"【译者】{res.get('byline') or '—'}｜【部类】{res.get('category') or '—'}",
            f"【卷数】{len(res['juans']) if isinstance(res['juans'], list) else res['juans']}｜【字数】{res.get('chars')}",
            f"【链接】{res['link']}",
        ]
        if not res["hosted"]:
            lines.append("【提示】deerpark 未收录全文，仅有目录信息")
        if res.get("summary"):
            lines.append("【AI 导读】" + strip_html(res["summary"]))
        emit(res, args.json, lines)
        return
    row = local_file_for_work(work)
    if not row:
        emit({"work": work, "error": "未找到"}, args.json, [f"未找到：{work}"])
        sys.exit(1)
    res = row_brief(row)
    res.update({"extent": row.get("卷數"), "source": "本地经库", "file": row["_path"]})
    lines = [
        f"《{res['title']}》（{res['sid']}）",
        f"【译者】{res.get('byline') or '—'}｜【卷数】{res.get('extent') or '—'}｜【部类】{res.get('canon')}",
        f"【链接】{res['link']}",
        f"【本地文件】{row['_path']}",
        "【提示】deerpark 不可用，以上来自本地经库目录",
    ]
    emit(res, args.json, lines)


def cmd_title(args):
    q = args.query.strip()
    url = f"/api/search/title?q={urllib.parse.quote(q, safe='')}&limit={args.limit}"
    d = dp_json(url)
    if d and d.get("results") is not None:
        res = {"query": q, "source": "deerpark.app", "total": d.get("total"), "results": d.get("results", [])}
        lines = [f"经题搜索『{q}』：共 {res['total']} 条（deerpark.app）"]
        for r in res["results"]:
            wid = (r.get("id") or "").replace("cbeta:", "")
            lines.append(f"  《{r.get('title')}》{('（' + r['alias'] + '）') if r.get('alias') else ''} {r.get('byline') or ''}｜{r.get('sections')} 卷｜{r.get('chars')} 字｜{r.get('category') or ''}｜{DEERPARK}/cbeta/{wid}")
        emit(res, args.json, lines)
        return
    # 本地兜底
    load_catalog()
    rows = [r for r in load_catalog() if q in r.get("經名", "") or q in r.get("譯著", "")]
    rows = rows[: args.limit]
    res = {"query": q, "source": "本地经库", "total": len(rows), "results": [row_brief(r) for r in rows]}
    lines = [f"经题搜索『{q}』：本地经库命中 {len(rows)} 条（deerpark 不可用）"]
    for r in rows:
        lines.append(f"  《{r['經名']}》（{r['經號']}）{r.get('譯著') or ''}｜{r.get('卷數') or ''}")
    emit(res, args.json, lines)


def cmd_toc(args):
    work = normalize_work_id(args.work)
    d = dp_json(f"/api/v1/toc/{urllib.parse.quote(work, safe='')}")
    if not d or d.get("error"):
        emit({"work": work, "error": "deerpark 目录不可用"}, args.json, [f"无法获取目录：{work}"])
        sys.exit(1)
    mulu = d.get("mulu") or []
    juans = d.get("juans") or []
    res = {"work": work, "source": "deerpark.app", "juans": len(juans), "mulu": mulu[: args.limit]}
    lines = [f"《{work}》目录：{len(juans)} 卷，{len(mulu)} 个条目"]
    for m in mulu[: args.limit]:
        lines.append("  " * (m.get("indent") or 1) + f"{m.get('title')}（卷{m.get('juan')}，行 {m.get('lb')}）")
    if len(mulu) > args.limit:
        lines.append(f"  …其余 {len(mulu) - args.limit} 条省略")
    emit(res, args.json, lines)


def cmd_dict(args):
    term = args.term.strip()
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
        emit({"term": args.term, "error": "未找到词条"}, args.json, [f"辞书未找到：{args.term}"])
        sys.exit(1)
    entries = [{"dict": e.get("dict"), "expl": strip_html(e.get("expl", ""))} for e in d.get("data", [])]
    res = {"term": d.get("word", term), "source": "deerpark.app（五部佛学辞典）", "entries": entries}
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
    lines = [f"佛经故事『{q}』：共 {d.get('total')} 则"]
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
    lines = [f"精华教授『{q}』：共 {d.get('total')} 条"]
    for h in items:
        lines.append(f"● {h.get('title')}（{h.get('work_title') or ''}）")
        lines.append("  原文：" + clip(strip_html(h.get("original_text", "")), 160))
        lines.append("  解读：" + clip(strip_html(h.get("explanation", "")), 160))
    emit(res, args.json, lines)


def cmd_cite(args):
    work = normalize_work_id(args.work)
    row = local_file_for_work(work)
    if row:
        res = {
            "work": work, "sid": row.get("經號"), "title": row.get("經名"),
            "byline": row.get("譯著"),
            "citation": f"《{row.get('經名')}》（CBETA {work}，{row.get('經號')}）",
            "link": f"{DEERPARK}/cbeta/{work}",
        }
        emit(res, args.json, [res["citation"], f"【译者】{res['byline'] or '—'}", f"【链接】{res['link']}"])
        return
    d = dp_json(f"/api/v1/work/{urllib.parse.quote(work, safe='')}")
    if d and not d.get("error"):
        res = {
            "work": work, "title": d.get("title"), "byline": d.get("byline"),
            "citation": f"《{d.get('title')}》（CBETA {work}）",
            "link": (d.get("urls") or {}).get("read", f"{DEERPARK}/cbeta/{work}"),
        }
        emit(res, args.json, [res["citation"], f"【链接】{res['link']}"])
        return
    emit({"work": work, "error": "未找到"}, args.json, [f"未找到经号：{work}"])
    sys.exit(1)


def cmd_doctor(args):
    checks = []
    rows = load_catalog() if os.path.isfile(CATALOG) else []
    checks.append(("本地经库 catalog.tsv", os.path.isfile(CATALOG), f"{len(rows)} 部"))
    n_txt = sum(len(fs) for _, _, fs in os.walk(TXT_DIR)) if os.path.isdir(TXT_DIR) else 0
    checks.append(("本地经文目录 经文/", n_txt > 0, f"{n_txt} 个文件"))
    gaiji = os.path.join(LIB, "工具", "cbeta_gaiji", "cbeta_gaiji.csv")
    checks.append(("生僻字对照表", os.path.isfile(gaiji), gaiji))
    try:
        import requests  # noqa
        import aiohttp  # noqa
        checks.append(("Python 依赖 requests/aiohttp", True, "ok"))
    except Exception as e:
        checks.append(("Python 依赖 requests/aiohttp", False, str(e)))
    d = dp_json("/api/search/title?q=%E5%BF%83%E7%B6%93&limit=1")
    checks.append(("deerpark.app", bool(d and d.get("results")), "在线" if d else "不可达（将降级本地）"))
    api = cbeta()
    ok, info = False, "不可用（将降级本地引用）"
    if api:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                h = api.health()
            ok = bool(h)
            info = "在线" if ok else "异常"
        except Exception as e:
            info = f"异常: {e}"
    checks.append(("CBETA API", ok, info))
    lines = ["fodian 环境自检："]
    for name, ok, info in checks:
        lines.append(f"  [{'OK' if ok else 'FAIL'}] {name}：{info}")
    res = {"checks": [{"name": n, "ok": o, "info": i} for n, o, i in checks]}
    emit(res, args.json, lines)


# ────────────────────────── 入口 ──────────────────────────

def build_parser():
    p = argparse.ArgumentParser(prog="fodian.py", description="佛典统一检索（本地经库 + CBETA API + deerpark）")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, json_flag=True):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(func=fn)
        if json_flag:
            sp.add_argument("--json", action="store_true", help="输出 JSON")
        return sp

    sp = add("source", cmd_source, "查一句话/一句经文的出处（默认：本地精确 + CBETA 页码 + deerpark 链接）")
    sp.add_argument("query")

    sp = add("search", cmd_search, "本地经库全文检索")
    sp.add_argument("query")
    sp.add_argument("--canon", default=None, help="限定部类，如 T、X、J")
    sp.add_argument("--limit", type=int, default=8)
    sp.add_argument("--context", type=int, default=50, help="上下文摘录字数")

    sp = add("read", cmd_read, "读取经文（优先 deerpark Markdown，离线降级本地）")
    sp.add_argument("work")
    sp.add_argument("--juan", type=int, default=1)
    sp.add_argument("--max-chars", type=int, default=12000)

    sp = add("info", cmd_info, "一部经的元数据与 AI 导读")
    sp.add_argument("work")

    sp = add("title", cmd_title, "按经题/别名/译者搜经号")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=10)

    sp = add("toc", cmd_toc, "查看目录（品/卷）")
    sp.add_argument("work")
    sp.add_argument("--limit", type=int, default=60)

    sp = add("dict", cmd_dict, "查佛学名相（五部辞典）")
    sp.add_argument("term")

    sp = add("story", cmd_story, "找佛经故事")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=5)

    sp = add("highlight", cmd_highlight, "找精华教授/名句")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=5)

    sp = add("cite", cmd_cite, "生成某部经的标准引用格式")
    sp.add_argument("work")

    add("doctor", cmd_doctor, "环境自检（本地库 / 依赖 / 在线后端）", json_flag=True)
    return p


def main():
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
