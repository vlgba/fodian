# fodian — 佛典統一檢索

> 一個入口、三層後端、統一輸出。**預設先本地精確檢索，再聯網補頁碼與導讀，失敗自動降級。**

`fodian` 是一個面向漢文大藏經的檢索 Skill（適用於 WorkBuddy / Claude Code 等支援 `SKILL.md` 的 Agent 環境），把「這句話出自哪部經」「這部經講什麼」「這個名相怎麼解」等常見需求收斂成一組統一的命令列子命令，並輸出可直接引用的標準 CBETA 出處格式。

---

## 核心特性

| 後端 | 角色 | 何時使用 | 資料規模 |
|---|---|---|---|
| 本地經庫 `~/佛经库` | 逐字精確、離線可用 | 所有「找原文 / 找出處 / 搜詞」 | CBETA XML P5，5039 部，繁體 |
| CBETA API `cbdata.dila.edu.tw` | 學術引用（冊 / 頁 / 欄 / 行） | `source` 線上校驗、簡繁轉換 | CBETA 2026.R3 |
| deerpark.app 公開 API | 經題、元資料、AI 導讀、辭典、故事、名句、Markdown 經文 | `info / title / toc / read / dict / story / highlight` | 4303 部 + 衍生內容 |

- **離線優先**：無網路時自動降級到本地經庫，所有功能仍可用（頁碼校驗會標註「未聯網校驗」）。
- **逐字校驗**：引文一律來自檢索結果，保持繁體原樣，不改字、不省略、不自行加標點。
- **標準引用**：直接產出含冊、經號、頁、欄、行的 CBETA 引用格式。
- **簡繁通吃**：使用者以簡體提問時，透過內建簡→繁對照表（3882 對，離線可用）自動轉換後檢索。
- **來源分層**：經文原文與 deerpark 的 AI 導讀嚴格區分，轉述時必須標註。

---

## 安裝

1. 將本倉庫放入 Agent 的 skills 目錄（以 WorkBuddy 為例）：

```bash
git clone https://github.com/vlgba/fodian.git ~/.workbuddy-ai/skills/fodian
```

2. 安裝 Python 依賴（Python 3.8+）：

```bash
pip install requests aiohttp
```

3. 準備本地經庫（可選，但強烈建議；沒有本地庫時僅能使用線上後端）：

本地經庫預設位於 `~/佛经库`，可用環境變數 `CBETA_HOME` 覆蓋，目錄結構見 [`references/local_library.md`](references/local_library.md)。它由 CBETA 官方 XML P5 轉換而來，包含：

```
~/佛经库/
├── cbeta-xml/     原始 XML（按部類分目錄，如 T/T08/T08n0235.xml）
├── 经文/           5039 部乾淨繁體文本
├── catalog.tsv    總目錄
└── 工具/cbeta_gaiji/  生僻字對照表
```

4. 環境自檢：

```bash
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py doctor
```

---

## 快速開始

```bash
# 1. 一句話出自哪部經（最常用：本地命中 → CBETA 補頁碼 → deerpark 連結）
python3 scripts/fodian.py source "應無所住而生其心"

# 2. 主題 / 關鍵詞全文檢索（可指定藏經代碼、限制條數）
python3 scripts/fodian.py search "如來藏" --canon T --limit 8

# 3. 讀經（預設 deerpark Markdown，斷網自動讀本地）
python3 scripts/fodian.py read T0235 --juan 1

# 4. 認識一部經：經名 / 譯者 / 卷數 / 字數 / AI 導讀 → 品目
python3 scripts/fodian.py info T0235
python3 scripts/fodian.py toc T0235

# 5. 知道經名找經號（支援簡體、拼音縮寫 jgj）
python3 scripts/fodian.py title "金剛經"

# 6. 查佛學名相（五部辭典）
python3 scripts/fodian.py dict "如來藏"

# 7. 找佛經故事 / 精華名句
python3 scripts/fodian.py story "布施"
python3 scripts/fodian.py highlight "空"

# 8. 只要標準引用格式
python3 scripts/fodian.py cite T0235
```

所有子命令均支援 `--json` 輸出結構化結果；經號可寫 `T0235`、`T08n0235`、`cbeta:T0235`；各子命令 `--help` 可看完整參數。

---

## 子命令一覽

| 子命令 | 用途 |
|---|---|
| `source` | 查一句話 / 一句經文的出處（本地逐字 + CBETA 頁碼 + deerpark 連結） |
| `search` | 本地經庫全文檢索（KWIC 上下文） |
| `read` | 讀取經文（deerpark Markdown 優先，離線降級本地） |
| `info` | 一部經的元資料與 AI 導讀 |
| `title` | 按經題 / 別名 / 譯者搜經號 |
| `toc` | 查看目錄（品 / 卷） |
| `dict` | 查佛學名相（五部辭典） |
| `story` | 找佛經故事 |
| `highlight` | 找精華教授 / 名句 |
| `cite` | 生成某部經的標準引用格式 |
| `doctor` | 環境自檢（本地庫 / 依賴 / 線上後端） |

---

## 輸出規範

1. 引文必須逐字來自檢索結果，保持繁體原樣，不改字、不省略、不自行加標點。
2. 出處優先採用 `source` 返回的 `citation`，例如：
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA 2026.R3, T08, no. 0235, p. 0749c22)`。
3. 附閱讀連結：`https://deerpark.app/cbeta/{work_id}`（多卷可加 `/{juan}`）。
4. 區分來源層級：`【原文】` 是經文；`【AI 導讀】`、`explanation`、`summary` 屬 deerpark 的 AI 生成內容，轉述時須標註。
5. 檢索不到就如實說明未找到，可建議換繁體或換關鍵詞，絕不憑記憶編造引文。

---

## 降級規則（腳本已內建）

- `source`：本地逐字命中 → CBETA `find_source` 補頁碼；CBETA 不可用 → 本地出處（無頁碼）；本地未命中 → deerpark 全文檢索（標註未校驗）。
- `read`：deerpark Markdown 優先 → 失敗讀本地 `经文/` 檔案。
- `info / title / toc`：deerpark 優先 → 失敗以本地 `catalog.tsv` 兜底。
- 線上請求均有 7–8 秒逾時，失敗僅於 stderr 輸出 `[warn]`，不阻塞主結果。
- 本地庫位置可用環境變數 `CBETA_HOME` 覆蓋（預設 `~/佛经库`）。

---

## 目錄結構

```
fodian/
├── SKILL.md                      Skill 主文件（Agent 讀取的入口與決策樹）
├── references/
│   ├── canon_codes.md            藏經代碼（部類代號）
│   ├── cbeta_endpoints.md        CBETA API 端點
│   ├── citation_format.md        標準引用格式
│   ├── deerpark_endpoints.md     deerpark 全端點
│   ├── deerpark_recipes.md       deerpark 組合用法
│   └── local_library.md          本地經庫結構、重建與更新
└── scripts/
    ├── fodian.py                 統一 CLI（11 個子命令）
    ├── cbeta_api.py              CBETA API 封裝（快取、重試、限流）
    └── data/s2t.txt              簡→繁對照表（OpenCC 首候選，3882 對）
```

---

## 資料來源與致謝

- **CBETA 中華電子佛典協會**（<https://cbeta.org>）：大藏經底本與 API，資料版本 2026.R3。
- **deerpark.app**（<https://deerpark.app>）：公開 API、AI 導讀、辭典與閱讀連結。
- **OpenCC**：簡繁對照表來源。

經文資料的著作權歸 CBETA 基金會及相關權利人所有，本專案僅提供檢索工具，供學習與研究使用。
