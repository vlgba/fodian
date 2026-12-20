#!/usr/bin/env python3
"""从零搭建 fodian 本地经库（~/佛经库 或 $CBETA_HOME）

步骤：
  1) --download  下载 CBETA xml-p5 与 cbeta_gaiji 到本地（可选 --mirror 加速）
  2) 转换 XML → 干净繁体纯文本 经文/<部类>/<经号>_<经名>.txt
  3) 生成 catalog.tsv

用法：
  python3 scripts/build_library.py --download          # 下载 + 转换 + 目录
  python3 scripts/build_library.py                     # 已有 XML 时只转换 + 目录
  python3 scripts/build_library.py --mirror https://gh-proxy.com/
  python3 scripts/build_library.py --catalog-only      # 只重建 catalog.tsv
"""
import argparse
import csv
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

BASE = os.environ.get("CBETA_HOME", os.path.expanduser("~/佛经库"))
SRC = os.path.join(BASE, "cbeta-xml")
OUT = os.path.join(BASE, "经文")
GAJI_DIR = os.path.join(BASE, "工具", "cbeta_gaiji")
GAJI_CSV = os.path.join(GAJI_DIR, "cbeta_gaiji.csv")
CATALOG = os.path.join(BASE, "catalog.tsv")

XML_URL = "https://github.com/cbeta-org/xml-p5/archive/refs/heads/master.tar.gz"
GAJI_URL = "https://github.com/cbeta-org/cbeta_gaiji/archive/refs/heads/master.tar.gz"

TEI = "{http://www.tei-c.org/ns/1.0}"
CB = "{http://www.cbeta.org/ns/1.0}"
SKIP_TAGS = {"note", "ref", "anchor", "listWit", "rdg", "wit", "cb:note", "figure", "graphic", "milestone"}
BLOCK_TAGS = {"p", "head", "lg", "l", "div", "trailer", "byline", "docTitle", "titlePage", "epigraph", "argument", "seg"}

CANON_NAMES = {
    # 部類名依 CBETA 官方《藏經代碼》表（cbetaonline.dila.edu.tw/doc/zh/02-02_id.php）
    # 2026-12-18 校正：原手填表大面積沿用相鄰部類標題，詳見工作記憶。
    "T": "大正新脩大藏經", "X": "卍新纂大日本續藏經", "J": "嘉興大藏經", "K": "高麗大藏經",
    "A": "趙城金藏", "B": "大藏經補編", "C": "中華大藏經", "D": "國家圖書館善本佛典",
    "F": "房山石經", "G": "佛教大藏經", "GA": "中國佛寺史志彙刊", "GB": "中國佛寺志叢刊",
    "I": "北朝佛教石刻拓片百品", "L": "乾隆大藏經", "LC": "呂澂佛學著作集", "M": "卍正藏經",
    "N": "漢譯南傳大藏經", "P": "永樂北藏", "S": "宋藏遺珍", "TX": "太虛大師全書",
    "U": "洪武南藏", "Y": "印順法師佛學著作集", "YP": "演培法師全集", "ZS": "正史佛教資料類編",
    "ZW": "藏外佛教文獻", "CC": "CBETA 選集",
    # 以下 15 個為官方表其餘代號（本地暫未收經，補全以備重建時正確命名）
    "AC": "趙城金藏（中國國家圖書館館藏）", "GJ": "福州藏", "JM": "嘉興藏（民族版）",
    "JT": "嘉興藏（日本東京大學收藏）", "KZ": "高麗藏（日本增上寺所藏）", "PN": "普寧藏",
    "Q": "磧砂藏", "QC": "磧砂藏（線裝書局版）", "R": "卍續藏", "SS": "大日本校訂大藏經",
    "SX": "思溪藏（中國國家圖書館館藏）", "SZ": "思溪藏（日本增上寺所藏）",
    "TW": "大正新脩大藏經", "YN": "永樂南藏", "Z": "卍大日本續藏經",
    "M1": "呂澂佛學著作集",  # 非官方代號：舊手填表遺留，保留以相容舊資料
}


def download(url, dest):
    print(f"downloading {url}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    t0 = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "fodian-build/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, length=1024 * 256)
    print(f"  -> {dest} ({os.path.getsize(dest) / 1048576:.0f} MB, {time.time() - t0:.0f}s)")


def download_and_extract(prefix):
    os.makedirs(BASE, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="fodian-dl-")
    try:
        if not os.path.isdir(os.path.join(SRC, "T")):
            tgz = os.path.join(tmp, "xml-p5.tar.gz")
            download(prefix + XML_URL, tgz)
            print("extracting xml-p5 ...")
            os.makedirs(SRC, exist_ok=True)
            with tarfile.open(tgz, "r:gz") as tf:
                for m in tf:
                    parts = m.name.split("/", 1)
                    if len(parts) < 2 or not parts[1]:
                        continue
                    m.name = parts[1]
                    tf.extract(m, SRC)
        if not os.path.isfile(GAJI_CSV):
            tgz = os.path.join(tmp, "gaiji.tar.gz")
            download(prefix + GAJI_URL, tgz)
            os.makedirs(GAJI_DIR, exist_ok=True)
            with tarfile.open(tgz, "r:gz") as tf:
                for m in tf:
                    parts = m.name.split("/", 1)
                    if len(parts) < 2 or not parts[1]:
                        continue
                    m.name = parts[1]
                    tf.extract(m, GAJI_DIR)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def load_gaiji():
    gaiji = {}
    if not os.path.isfile(GAJI_CSV):
        print(f"[warn] gaiji table not found: {GAJI_CSV} (缺字将输出 □)")
        return gaiji
    with open(GAJI_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            ch = row.get("uni_char") or row.get("norm_uni_char") or row.get("norm_big5_char") or ""
            gaiji[row["ID"]] = ch or "□"
    return gaiji


def local(tag):
    for ns in (TEI, CB):
        if tag.startswith(ns):
            return tag[len(ns):]
    return tag


def render(elem, out, gaiji):
    name = local(elem.tag)
    if name in SKIP_TAGS:
        return
    if name == "app":
        lem = elem.find(f"{TEI}lem")
        if lem is not None:
            render(lem, out, gaiji)
        else:
            for ch in elem:
                render(ch, out, gaiji)
        return
    if name == "g":
        ref = elem.get("ref") or ""
        cid = ref.lstrip("#").split()[0] if ref else ""
        out.append(gaiji.get(cid, "□"))
        return
    if name == "lb":
        return
    if elem.text:
        out.append(elem.text.replace("\n", "").replace("\r", ""))
    for ch in elem:
        render(ch, out, gaiji)
        if ch.tail:
            out.append(ch.tail.replace("\n", "").replace("\r", ""))
    if name == "l":
        out.append("\n")
    if name in BLOCK_TAGS:
        out.append("\n")


def clean(text):
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def convert_all():
    gaiji = load_gaiji()
    if not os.path.isdir(SRC):
        sys.exit(f"XML directory not found: {SRC}（先运行 --download 或手动放置 CBETA xml-p5）")
    os.makedirs(OUT, exist_ok=True)
    rows, errors = [], []
    canons = sorted(d for d in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, d)))
    total = sum(len(files) for c in canons for _, _, files in os.walk(os.path.join(SRC, c)))
    done, t0 = 0, time.time()
    for canon in canons:
        odir = os.path.join(OUT, canon)
        os.makedirs(odir, exist_ok=True)
        for root, _, files in os.walk(os.path.join(SRC, canon)):
            for fn in sorted(files):
                if not fn.endswith(".xml"):
                    continue
                sid = fn[:-4]
                try:
                    rootel = ET.parse(os.path.join(root, fn)).getroot()
                    header = rootel.find(f"{TEI}teiHeader")
                    title = author = extent = ""
                    if header is not None:
                        ts = header.find(f"{TEI}fileDesc/{TEI}titleStmt")
                        if ts is not None:
                            for t in ts.findall(f"{TEI}title"):
                                if t.get("level") == "m" and (t.text or "").strip():
                                    title = t.text.strip()
                                    break
                            if not title:
                                for t in ts.findall(f"{TEI}title"):
                                    if (t.text or "").strip() and "No." in t.text:
                                        m = re.search(r"No\.\s*\d+\s*(.+)", t.text)
                                        title = m.group(1).strip() if m else t.text.strip()
                                        break
                            a = ts.find(f"{TEI}author")
                            if a is not None and a.text:
                                author = a.text.strip()
                        ext = header.find(f"{TEI}fileDesc/{TEI}extent")
                        if ext is not None and ext.text:
                            extent = ext.text.strip()
                    body = rootel.find(f"{TEI}text/{TEI}body")
                    out = []
                    if body is not None:
                        render(body, out, gaiji)
                    text = clean("".join(out))
                    if not text:
                        done += 1
                        continue
                    title = title or sid
                    fname = f"{sid}_{re.sub(r'[\\\\/:*?\"<>|]', '', title)[:40]}.txt"
                    fpath = os.path.join(odir, fname)
                    with open(fpath, "w", encoding="utf-8") as w:
                        w.write(f"《{title}》\n")
                        w.write(f"出處：{CANON_NAMES.get(canon, canon)}（{sid}）\n")
                        if author:
                            w.write(f"譯著：{author}\n")
                        if extent:
                            w.write(f"卷數：{extent}\n")
                        w.write("────────────────────\n\n")
                        w.write(text + "\n\n")
                        w.write("────────────────────\n")
                        w.write("資料來源：CBETA 中華電子佛典基金會（XML P5），非商業使用\n")
                    rows.append((canon, CANON_NAMES.get(canon, canon), sid, title, author, extent,
                                 f"经文/{canon}/{fname}", str(os.path.getsize(fpath))))
                except Exception as e:
                    errors.append((sid, str(e)))
                done += 1
                if done % 500 == 0:
                    print(f"[{time.time() - t0:6.0f}s] {done}/{total}", flush=True)
    write_catalog(rows)
    print(f"DONE {done} files, {len(rows)} texts, {len(errors)} errors, {time.time() - t0:.0f}s")
    if errors:
        print("ERRORS:", errors[:10])


def write_catalog(rows):
    with open(CATALOG, "w", encoding="utf-8") as w:
        w.write("部類\t部類名\t經號\t經名\t譯著\t卷數\t文件\t文件字節數\n")
        for r in rows:
            w.write("\t".join(r) + "\n")


def rebuild_catalog():
    rows = []
    if not os.path.isdir(OUT):
        sys.exit(f"text directory not found: {OUT}")
    for canon in sorted(os.listdir(OUT)):
        cdir = os.path.join(OUT, canon)
        if not os.path.isdir(cdir):
            continue
        for fn in sorted(os.listdir(cdir)):
            fp = os.path.join(cdir, fn)
            try:
                with open(fp, encoding="utf-8") as f:
                    head = [f.readline() for _ in range(4)]
                m = re.match(r"《(.+)》", head[0])
                title = m.group(1) if m else fn
                m = re.search(r"（(\w+)）", head[1])
                sid = m.group(1) if m else fn[:8]
                author, extent = "", ""
                for line in head[2:4]:
                    mm = re.match(r"譯著：(.*)", line)
                    if mm:
                        author = mm.group(1).strip()
                    mm = re.match(r"卷數：(.*)", line)
                    if mm:
                        extent = mm.group(1).strip()
                rows.append((canon, CANON_NAMES.get(canon, canon), sid, title, author, extent,
                             f"经文/{canon}/{fn}", str(os.path.getsize(fp))))
            except Exception as e:
                print("ERR", fn, e, flush=True)
    write_catalog(rows)
    print(f"catalog: {len(rows)} texts -> {CATALOG}")


def main():
    ap = argparse.ArgumentParser(description="Build fodian local canon library from CBETA XML")
    ap.add_argument("--download", action="store_true", help="下载 CBETA xml-p5 与 cbeta_gaiji")
    ap.add_argument("--mirror", default="", help="下载前缀，如 https://gh-proxy.com/")
    ap.add_argument("--catalog-only", action="store_true", help="只重建 catalog.tsv")
    args = ap.parse_args()
    print(f"library home: {BASE}")
    if args.download:
        download_and_extract(args.mirror)
    if args.catalog_only:
        rebuild_catalog()
    else:
        convert_all()


if __name__ == "__main__":
    main()
