# 本地經庫說明（~/佛經庫）

由 CBETA 官方 XML P5 轉換而來，`fodian.py` 的 `source / search / read / info / verify` 離線路徑直接讀取它。

下列 `$D` 為動態解析的 fodian 安裝目錄（可用 `FODIAN_HOME` 指定；新路徑優先、舊路徑相容）：

```bash
D="$(for d in "${FODIAN_HOME:-}" "$HOME/.workbuddy/skills/fodian" "$HOME/.workbuddy-ai/skills/fodian"; do [ -n "$d" ] && [ -f "$d/scripts/fodian.py" ] && { printf '%s' "$d"; break; }; done)"
```

## 從零搭建

```bash
# 1) 下載 CBETA xml-p5（約 540MB，解壓約 2.0G）與 cbeta_gaiji，並轉換 + 生成目錄
python3 "$D/scripts/build_library.py" --download
# GitHub 直連慢時用鏡像：
python3 "$D/scripts/build_library.py" --download --mirror https://gh-proxy.com/

# 2) 已有 XML、只重新轉換：
python3 "$D/scripts/build_library.py"

# 3) 只重建 catalog.tsv：
python3 "$D/scripts/build_library.py" --catalog-only
```

腳本會自動下載、解壓、去掉校勘異文/注釋/腳注、還原生僻字、去除 `<lb>` 源碼換行，並寫入 `catalog.tsv`（約 1–2 分鍾）。

## 目錄結構

```
~/佛经库/                       （可用環境變量 CBETA_HOME 覆蓋）
├── cbeta-xml/     2.0G   CBETA 官方原始 XML（按部類分目錄，如 T/T08/T08n0235.xml）
├── 经文/           774M   5039 部乾淨繁體文本：经文/<部類>/<經號>_<經名>.txt
├── catalog.tsv           總目錄：部類 部類名 經號 經名 譯著 卷數 文件 文件字節數
├── 工具/cbeta_gaiji/     生僻字對照表 cbeta_gaiji.csv（31667 條）
└── scripts/              convert.py / build_catalog.py / search.py
```

## 經號映射

- 本地文件與 `catalog.tsv` 的經號是 CBETA 冊號形式：`T08n0235`、`X01n0001`、`J01nA042`
- deerpark 的 work_id 去掉冊號：`T0235`、`X0001`、`JA042`（`fodian.py` 自動轉換）

## 轉換腳本已修復的兩個問題

1. `convert.py` 寫目錄時 `len(text)` 為 int 無法 `join` → 已改為 `str(len(text))`
2. CBETA XML 源文件在 `<lb>` 行號前帶源碼換行，原腳本丟掉 `<lb>` 卻保留 `\n`，導致經文被斷成半句（整句檢索漏命中）→ 已在 `render()` 中清除文本節點換行

## 重建 / 更新

```bash
# 更新 XML 底本（GitHub 直連慢時可用鏡像下載 tarball 後覆蓋 cbeta-xml/）
cd ~/佛经库/cbeta-xml && git pull

# 重新生成文本與目錄（約 1 分鍾）
cd ~/佛经库 && python3 scripts/convert.py && python3 scripts/build_catalog.py

# 自檢
python3 "$D/scripts/fodian.py" doctor
```

注意：`scripts/build_library.py` 已內置上述兩個修復；若從上游 `dazangjing-skill` 重新拉取 `convert.py`，需要重新打上補丁（`fodian/scripts` 自帶 `build_library.py`，不依賴它）。
