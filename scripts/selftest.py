#!/usr/bin/env python3
"""fodian 自檢 / 回歸測試

用法：
  python3 scripts/selftest.py            # 全部（含在線後端）
  python3 scripts/selftest.py --offline  # 僅離線/本地檢查
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FODIAN = os.path.join(HERE, "fodian.py")
sys.path.insert(0, HERE)

PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {name}" + (f" — {detail}" if detail else ""))


def run(args, env_extra=None, timeout=60):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    p = subprocess.run([sys.executable, FODIAN] + args, capture_output=True, text=True,
                       timeout=timeout, env=env)
    try:
        data = json.loads(p.stdout) if p.stdout.strip().startswith("{") else None
    except Exception:
        data = None
    return p.returncode, data, p.stdout, p.stderr


def main():
    offline_only = "--offline" in sys.argv
    print("fodian selftest")
    print(f"script: {FODIAN}")

    print("\n[1] 純函數 / 轉換表")
    import fodian
    check("VERSION 已定義", bool(getattr(fodian, "VERSION", "")))
    check("to_traditional 雲何保持原樣", fodian.to_traditional("云何") == "云何")
    check("to_traditional 眾生→眾生", fodian.to_traditional("众生") == "眾生")
    check("to_traditional 輪回→輪迴", fodian.to_traditional("轮回") == "輪迴")
    check("to_traditional 應無所住而生其心",
          fodian.to_traditional("应无所住而生其心") == "應無所住而生其心")
    check("normalize_work_id T08n0235→T0235", fodian.normalize_work_id("T08n0235") == "T0235")
    check("normalize_work_id cbeta:T0235→T0235", fodian.normalize_work_id("cbeta:T0235") == "T0235")
    check("normalize_cite 行首→經號", fodian.normalize_cite("T08n0235_p0749c22") == "T0235")
    check("normalize_cite fojin URN 保留",
          fodian.normalize_cite("fojin:cbeta/T0235.1") == "fojin:cbeta/T0235.1")
    check("異體字表已載入", len(fodian._load_variants()) >= 18,
          f"{len(fodian._load_variants())} 字")
    check("異體展開 恆≡恒", fodian.variant_forms("恆河沙") == ["恆河沙", "恒河沙"])
    check("異體展開 缽≡鉢≡钵", set(fodian.variant_forms("缽")) == {"缽", "鉢", "钵"})

    # 重建腳本的部類名映射須與官網藏經代碼表同步（避免缺代號回退成原始代碼）
    import ast
    import re
    root = os.path.dirname(HERE)
    build_src = open(os.path.join(HERE, "build_library.py"), encoding="utf-8").read()
    canon_map = {}
    for node in ast.parse(build_src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CANON_NAMES" for t in node.targets):
            canon_map = ast.literal_eval(node.value)
            break
    codes_src = open(os.path.join(root, "references", "canon_codes.md"), encoding="utf-8").read()
    official = set(re.findall(r"^\|\s*([A-Z]{1,3})\s*\|", codes_src, re.M))
    check("官方 41 代號全數映射", len(official) == 41 and official.issubset(canon_map),
          f"官方 {len(official)}、映射 {len(canon_map)}、缺 {sorted(official - set(canon_map))}")
    check("相容代號 M1 與關鍵映射正確",
          canon_map.get("M1") == "呂澂佛學著作集" and canon_map.get("AC", "").startswith("趙城金藏")
          and canon_map.get("LC") == "呂澂佛學著作集" and canon_map.get("TX") == "太虛大師全書"
          and canon_map.get("YP") == "演培法師全集" and canon_map.get("ZW") == "藏外佛教文獻")

    print("\n[2] CLI 基本")
    p = subprocess.run([sys.executable, FODIAN, "--help"], capture_output=True, text=True)
    cmds = ["source", "search", "read", "info", "title", "toc", "dict", "story",
            "highlight", "cite", "verify", "parallels", "commentaries", "entity",
            "revision", "catalog", "sanskrit", "doctor"]
    missing = [c for c in cmds if c not in p.stdout]
    check("18 個子命令都在 --help 中", not missing, f"missing={missing}" if missing else "18/18")
    p = subprocess.run([sys.executable, FODIAN, "--version"], capture_output=True, text=True)
    check("--version 輸出版本號", p.stdout.strip().startswith("fodian "), p.stdout.strip())
    installer = os.path.join(os.path.dirname(HERE), "install.sh")
    p = subprocess.run(["bash", installer, "--print-target"], capture_output=True, text=True)
    check("install.sh 動態解析目標目錄",
          p.returncode == 0 and p.stdout.strip().endswith("/skills/fodian"), p.stdout.strip())
    p = subprocess.run(["bash", installer, "--print-target", "/tmp/fodian-target"],
                       capture_output=True, text=True)
    check("install.sh 支援明確指定目標", p.stdout.strip() == "/tmp/fodian-target", p.stdout.strip())
    p = subprocess.run(["bash", installer, "--print-target"], capture_output=True, text=True,
                       env=dict(os.environ, FODIAN_HOME="/tmp/fodian-env"))
    check("install.sh 支援 FODIAN_HOME", p.stdout.strip() == "/tmp/fodian-env", p.stdout.strip())
    p = subprocess.run([sys.executable, FODIAN, "info", "--help"], capture_output=True, text=True)
    check("info 支援 --juan/--limit", "--juan" in p.stdout and "--limit" in p.stdout)

    has_lib = os.path.isdir(fodian.TXT_DIR) and os.path.isfile(fodian.CATALOG)

    print("\n[3] 本地經庫")
    if has_lib:
        rc, d, out, err = run(["source", "应无所住而生其心", "--json"])
        ok = bool(d and d.get("primary") and d["primary"].get("work_id") == "T0235")
        check("source 簡體整句 → T0235", ok,
              (d or {}).get("primary", {}).get("citation", "") if ok else (err or out)[:120])
        rc, d, out, err = run(["search", "众生皆有佛性", "--limit", "3", "--json"])
        check("search 簡體詞組（眾生）有結果", bool(d and d.get("count", 0) > 0),
              f"count={d.get('count') if d else 'n/a'}")
    else:
        print("  [SKIP] 未安裝本地經庫（~/佛经库），跳過本地檢索檢查")

    print("\n[4] 離線切換（模擬斷網）")
    dead = {"https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9",
            "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9",
            "FODIAN_NO_CACHE": "1"}
    if has_lib:
        rc, d, out, err = run(["verify", "应无所住而生其心", "--json"], env_extra=dead)
        ok = bool(d and d.get("verdict") is None and d.get("local", {}).get("found"))
        check("verify 離線僅報本地", ok, f"verdict={d.get('verdict') if d else 'n/a'}")
    rc, d, out, err = run(["parallels", "T0251", "--json"], env_extra=dead)
    check("parallels 離線報錯退出", rc == 1 and bool(d and d.get("error")))
    rc, d, out, err = run(["revision", "36820", "--json"], env_extra=dead)
    check("revision 離線明確報連線失敗", bool(d and d.get("error")))
    rc, d, out, err = run(["sanskrit", "heart", "--json"], env_extra=dead)
    check("sanskrit 離線明確報連線失敗", bool(d and d.get("error")))
    rc, d, out, err = run(["catalog", "T0250", "--catalogs", "--json"], env_extra=dead)
    check("catalog --catalogs 離線仍回本地目錄著錄",
          bool(d and d.get("error") and d.get("catalogs")))

    if offline_only:
        print(f"\n離線模式：PASS {PASS} / FAIL {FAIL}")
        sys.exit(1 if FAIL else 0)

    cache_dir = tempfile.mkdtemp(prefix="fodian-cache-")
    os.environ["FODIAN_CACHE_DIR"] = cache_dir
    os.environ.pop("FODIAN_NO_CACHE", None)

    print("\n[5] 在線後端（fojin / CBETA / deerpark）")
    rc, d, out, err = run(["verify", "應無所住而生其心", "--json"])
    ok = bool(d and d.get("verdict") == "exact" and d.get("fojin", {}).get("verbatim"))
    check("verify 逐字命中", ok, f"verdict={d.get('verdict') if d else 'n/a'}")
    m = ((d or {}).get("fojin") or {}).get("matches") or []
    check("verify 返回標準引用", bool(m and "T08, no. 235" in (m[0].get("citation") or "")),
          (m[0].get("citation") if m else "")[:80])

    rc, d, out, err = run(["verify", "應無所住而生其心", "--cite", "T08n0235_p0749c22", "--json"])
    f = (d or {}).get("fojin") or {}
    check("verify 正確行首 → 行號一致", bool(f.get("cite_matched") and f.get("line_matched") is True))
    rc, d, out, err = run(["verify", "應無所住而生其心", "--cite", "T08n0235_p0749a01", "--json"])
    f = (d or {}).get("fojin") or {}
    check("verify 錯誤行首 → line_matched False", bool(f.get("cite_matched") and f.get("line_matched") is False))

    rc, d, out, err = run(["verify", "前世五百次回眸才換來今生擦肩而過", "--json"])
    check("verify 偽托句 → absent", bool(d and d.get("verdict") == "absent"))

    rc, d, out, err = run(["parallels", "T0251", "--json"])
    check("parallels 心經有平行文", bool(d and d.get("count", 0) > 0),
          f"count={d.get('count') if d else 'n/a'}")
    rc, d, out, err = run(["commentaries", "應無所住而生其心", "--json"])
    check("commentaries 金剛經有注疏", bool(d and d.get("matched") and d.get("commentaries")),
          f"total={d.get('total') if d else 'n/a'}")
    rc, d, out, err = run(["entity", "龍樹", "--json"])
    check("entity 龍樹有結果", bool(d and d.get("count", 0) > 0))
    rc, d, out, err = run(["cite", "--line", "T08n0235_p0749c22", "--json"])
    check("cite --line 返回 BibTeX", bool(d and d.get("bibtex") and "@book" in d["bibtex"]))

    # --file 批次核驗：一句真經文 + 一句偽托句
    vf = os.path.join(tempfile.gettempdir(), "fodian-selftest-verify.txt")
    with open(vf, "w", encoding="utf-8") as fh:
        fh.write("應無所住而生其心。\n前世五百次回眸才換來今生擦肩而過。\n")
    rc, d, out, err = run(["verify", "--file", vf, "--json"], timeout=120)
    counts = (d or {}).get("counts") or {}
    check("verify --file 批次核驗計數正確",
          d.get("checked") == 2 and counts.get("exact") >= 1 and counts.get("absent") >= 1,
          f"checked={d.get('checked')} counts={counts}")
    os.unlink(vf)

    print("\n[5b] deerpark 導讀與異體互通")
    rc, d, out, err = run(["info", "T0001", "--json"])
    check("info 有 AI 導讀與逐卷導讀",
          bool(d and d.get("summary") and d.get("juan_summary_total", 0) > 0),
          f"juan_total={d.get('juan_summary_total') if d else 'n/a'}")
    check("info 回傳逐卷導讀內容",
          bool(d and isinstance(d.get("juan_summaries"), list) and d["juan_summaries"]),
          f"呈現 {len((d or {}).get('juan_summaries') or [])} 篇")
    rc, d, out, err = run(["info", "T0001", "--juan", "3", "--json"])
    js = (d or {}).get("juan_summaries") or []
    check("info --juan 只回指定卷", bool(js) and all(x.get("juan") == 3 for x in js),
          f"卷數={[x.get('juan') for x in js]}")
    rc, d, out, err = run(["dict", "恒河沙", "--json"])
    check("dict 異體字互通（恒→恆）",
          bool(d and d.get("entries") and d.get("term")), f"term={(d or {}).get('term')}")
    rc, d, out, err = run(["dict", "缽", "--json"])
    check("dict 異體字互通（缽）", bool(d and d.get("entries")),
          f"term={(d or {}).get('term')}")

    print("\n[6] fojin 磁盤緩存")
    n_files = sum(len(fs) for _, _, fs in os.walk(cache_dir))
    check("在線查詢已寫入緩存", n_files > 0, f"{n_files} 個緩存文件")
    dead_nc = {k: v for k, v in dead.items() if k != "FODIAN_NO_CACHE"}
    rc, d, out, err = run(["verify", "應無所住而生其心", "--json"], env_extra=dead_nc)
    check("命中緩存時斷網仍可返回", bool(d and d.get("verdict") == "exact"),
          f"verdict={d.get('verdict') if d else 'n/a'}")
    rc, d, out, err = run(["--no-cache", "verify", "應無所住而生其心", "--json"], env_extra=dead_nc)
    check("--no-cache 斷網 → 切換為僅本地", bool(d and d.get("verdict") is None),
          f"verdict={d.get('verdict') if d else 'n/a'}")
    shutil.rmtree(cache_dir, ignore_errors=True)

    print("\n[6b] 考證輔助源（校訂考證 / 目錄規範 / GRETIL 梵文）")
    rc, d, out, err = run(["revision", "T08n0251_p0848c22", "--json"])
    revs = (d or {}).get("records") or []
    check("revision 行首 → 36820 校訂紀錄",
          bool(revs and any(r.get("編號") == "36820" and "莎婆" in (r.get("修訂後") or "") for r in revs)),
          f"count={len(revs)}")
    rc, d, out, err = run(["catalog", "T0250", "--json"])
    recs = (d or {}).get("records") or []
    check("catalog T0250 → CA0002270 與相關經典",
          bool(recs and recs[0].get("規範碼") == "CA0002270" and "No. 251" in (recs[0].get("相關經典") or "")),
          f"code={(recs[0].get('規範碼') if recs else 'n/a')}")
    rc, d, out, err = run(["sanskrit", "heart", "--edition", "vaidya-short",
                           "--grep", "rūpānna pṛthak", "--json"])
    check("sanskrit Vaidya 略本 → 梵文 IAST 命中",
          bool(d and d.get("matches") and "rūpānna pṛthak" in (d.get("text") or "")),
          f"edition={(d or {}).get('edition', '')[:40]}")

    print("\n[7] doctor")
    rc, d, out, err = run(["doctor", "--json"])
    checks = (d or {}).get("checks") or []
    skip = {"本地经库 catalog.tsv", "本地经文目录 经文/", "生僻字对照表"} if not has_lib else set()
    bad = [c["name"] for c in checks if not c.get("ok") and c["name"] not in skip]
    check("doctor 全部通過", bool(checks) and not bad, f"{len(checks)} 項" + (f" 失敗: {bad}" if bad else ""))
    check("doctor 檢查項數為 8", len(checks) == 8, f"{len(checks)} 項")
    check("doctor JSON key 名稱穩定",
          {"本地经库 catalog.tsv", "本地经文目录 经文/", "生僻字对照表"}.issubset(
              {c["name"] for c in checks}))

    print(f"\n結果：PASS {PASS} / FAIL {FAIL}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
