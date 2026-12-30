# fodian — 佛典統一檢索 Skill

**繁體中文** | [English](README.en.md)

> 一個入口，四層後端，統一輸出。默認先本地精確檢索，再聯網補頁碼、核驗與導讀，失敗時自動切換。

`fodian` 是面向漢文大藏經（並延伸至巴利/藏文平行文）的 Agent Skill，適用於 WorkBuddy / Claude Code 等支持 `SKILL.md` 的環境。把「這句話出自哪部經」「歷代注疏怎麼講」「心經的藏文平行文是什麼」等需求收斂成一組統一 CLI 子命令，輸出可直接引用的 CBETA 標準格式。

> **配套方法論的宗旨：深入經藏智慧如海。願景：中華文化全景呈現。** `fodian` 承擔其中的取證層——查原文、核出處、做引用；完整方法見下方[《佛典深度研究提示詞參考》](#佛典深度研究提示詞參考配套方法論)。

## 四層後端 ＋ 三項考證輔助源

| 後端 | 角色 | 何時使用 | 數據規模 |
|---|---|---|---|
| 本地經庫 `~/佛经库` | 逐字精確、離線可用 | `source` / `search` / 離線 `read` | CBETA XML P5，5039 部，繁體 |
| CBETA API `cbdata.dila.edu.tw` | 學術引用（冊/頁/欄/行） | `source` 在線校驗頁碼 | CBETA 2026.R3 |
| deerpark.app 公開 API | 經題、元數據、AI 導讀、辭典、故事、名句、Markdown 經文 | `info/title/toc/read/dict/story/highlight` | 4,303 部全文；4,267 部導讀（19,306 篇） |
| fojin MCP `mcp.fojin.ai` | 全庫引文核驗、跨藏平行文、經注對讀、知識圖譜、39 部辭典、語義檢索 | `verify/parallels/commentaries/entity/cite --line/search --fojin/dict --fojin` | 11,600+ 文本，660+ 源，免密鑰 |
| **輔助** CBETA 校訂考證資料庫 | 校訂前／後異文與依據本 | `revision` | revisiondb.cbeta.org |
| **輔助** DILA 佛經目錄規範資料庫 | 譯者、年代、同本異譯、梵藏經名 | `catalog [--catalogs]` | authority.dila.edu.tw ＋ 本地歷代目錄 |
| **輔助** GRETIL 梵文語料庫 | 梵文校本（IAST 原語言） | `sanskrit` | 標準略本、Vaidya 1961 廣／略本 |

## 核心特性

- **離線優先**：斷網時自動切換到本地經庫；`source` / `search` / `read` / `verify`（本地部分）仍可用。
- **逐字校驗**：引文一律來自檢索結果，保持繁體原樣，不改字、不省略、不自動加標點。
- **引文核驗**：`verify` 同時查本地 5039 部與 fojin 全庫，能區分「引文為真但出處錯」「行號不對」「藏經中不存在」；支持 `--file` 整篇逐句核驗。
- **跨藏平行文**：`parallels` 查漢↔巴↔藏對齊（心經、維摩詰、法華、小品般若、阿含↔尼柯耶、法句經等）。
- **經注對讀**：`commentaries` 返回歷代注家對某句經文的注疏，並強制聲明覆蓋邊界。
- **標準引用**：`cite --line` 直接產出 CBETA 行首、URN、BibTeX / RIS / CSL-JSON。
- **簡繁＋異體通吃**：詞組例外表（1058 條）+ 字表（3882 對，按 CBETA 用字校正）+ 異體字表（20 字／8 組，如 恆≡恒、缽≡鉢、於≡于）離線轉換，檢索時所有等價寫法合併去重，與 deerpark 2026-12 的互通行為對齊。
- **多後端切換**：`read` deerpark → 本地 → fojin；`dict` deerpark → fojin；在線請求 7–20 秒超時、429/5xx 自動重試一次。
- **結果緩存**：fojin 成功結果落盤 `~/.cache/fodian/fojin/`（TTL 30 天），重復核驗秒回，斷網命中緩存仍可用；`--no-cache` 或 `FODIAN_NO_CACHE=1` 可強制刷新。

## 安裝

```bash
git clone https://github.com/vlgba/fodian.git
bash fodian/install.sh                      # 動態判定：優先裝到 ~/.workbuddy/skills/fodian
# 或指定目錄：bash fodian/install.sh ~/.claude/skills/fodian
```

安裝目錄由腳本動態判定：優先 `~/.workbuddy/skills/fodian`（WorkBuddy 現行路徑），僅當該 `skills` 目錄不存在時才退回舊版 `~/.workbuddy-ai/skills/fodian`。可用 `bash fodian/install.sh --print-target` 查看解析結果，或設 `FODIAN_HOME=/你的/路徑` 明確指定。

依賴：Python 3.8+，`pip install requests aiohttp`（僅 CBETA 後端需要；deerpark/fojin 用標準庫 urllib）。
本地逐字檢索優先用 `rg`，沒有則用 `grep`，都沒有則退回純 Python 遍歷（Windows 可用）。

### 用提示詞一鍵安裝（給 Agent）

任何能 clone 倉庫的 Agent，收到下面這句提示詞就能自行完成安裝：

```
請幫我安裝 skill：https://github.com/vlgba/fodian
```

Agent 應執行：clone 倉庫 → `bash fodian/install.sh`（或指定目標目錄）→ 需要時 `pip install -r requirements.txt` → 跑 `python3 scripts/fodian.py doctor` 驗證。本地經庫為可選項，沒有它仍可用線上後端。

### 本地經庫（可選，但強烈建議）

默認路徑 `~/佛经库`，可用環境變量 `CBETA_HOME` 覆蓋。結構見 [`references/local_library.md`](references/local_library.md)：

```
~/佛经库/
├── cbeta-xml/             CBETA 官方 XML P5（約 2.0G）
├── 经文/                   5039 部乾淨繁體文本（約 774M）
├── catalog.tsv            全庫總目錄（部類/經號/經名/譯者/卷數/路徑/字數）
└── 工具/cbeta_gaiji/       生僻字對照表
```

### 自檢

```bash
# 動態定位安裝目錄（可用 FODIAN_HOME 指定；新路徑優先、舊路徑相容）
D="$(for d in "${FODIAN_HOME:-}" "$HOME/.workbuddy/skills/fodian" "$HOME/.workbuddy-ai/skills/fodian"; do [ -n "$d" ] && [ -f "$d/scripts/fodian.py" ] && { printf '%s' "$d"; break; }; done)"
python3 "$D/scripts/fodian.py" --version
python3 "$D/scripts/fodian.py" doctor
python3 "$D/scripts/selftest.py"            # 51 項回歸測試（含在線、deerpark 導讀與考證輔助源）
python3 "$D/scripts/selftest.py" --offline  # 僅離線/本地（27 項）
```

## 快速開始

```bash
# D 為上節動態解析出的安裝目錄；若跳過上節，先執行該節的 D="..." 一行
F="python3 $D/scripts/fodian.py"

# 1. 一句話出自哪部經（本地逐字 → CBETA 補頁碼 → deerpark 連結）
$F source "應無所住而生其心"

# 2. 核驗引文真偽與出處（fojin 全庫 + 本地）；核對所給引用與行號
$F verify "應無所住而生其心"
$F verify "應無所住而生其心" --cite T08n0235_p0749c22
$F verify --file article.txt            # 整篇逐句核驗

# 3. 全文檢索（--fojin 同時做全庫語義檢索）
$F search "眾生皆有佛性" --canon T --limit 8
$F search "如來藏" --fojin

# 4. 跨藏平行文 / 歷代注疏 / 知識圖譜
$F parallels T0251 --limit 5
$F commentaries "應無所住而生其心" --limit 10
$F entity "龍樹"

# 5. 閱讀與認識一部經
$F read T0235 --juan 1
$F info T0251
$F toc T0262
$F title "心經"

# 6. 辭典 / 故事 / 名句
$F dict "如來藏"            # deerpark 五部
$F dict "般若" --fojin      # fojin 39 部
$F story "布施"
$F highlight "空"

# 7. 標準引用（經號 / 行級 BibTeX / RIS / CSL）
$F cite T0235
$F cite --line T08n0235_p0749c22
$F cite --line T08n0235_p0749c22 --format bibtex

# 8. 版本考證：校訂異文 / 目錄著錄 / 梵文校本
$F revision T08n0251_p0848c22
$F catalog T0250 --catalogs
$F sanskrit heart --edition vaidya-short --grep "rūpānna pṛthak"
```

所有子命令均支持 `--json`；經號可寫 `T0235`、`T08n0235`、`cbeta:T0235`；各子命令 `--help` 查看完整參數。

## 子命令一覽

| 子命令 | 用途 | 依賴 |
|---|---|---|
| `source` | 查一句話/一句經文的出處 | 本地 + CBETA + deerpark |
| `verify` | 核驗引文真偽、經號/卷/行號是否對得上；`--file` 批量 | 本地 + fojin |
| `search` | 本地全文檢索；`--fojin` 加全庫語義檢索 | 本地（+ fojin） |
| `parallels` | 某經某卷的跨藏平行文（漢↔巴↔藏） | fojin |
| `commentaries` | 歷代注家對某句經文的注疏 | fojin |
| `entity` | 知識圖譜：人物/寺院/經典/宗派 | fojin |
| `read` | 讀經文（deerpark → 本地 → fojin） | 多後端 |
| `info` | 一部經的元數據與 AI 導讀＋逐卷導讀（`--juan`/`--limit`） | deerpark → 本地 |
| `title` | 按經題/別名/譯者搜經號 | deerpark → 本地 |
| `toc` | 目錄（品/卷） | deerpark |
| `dict` | 名相辭典（五部；`--fojin` 39 部） | deerpark → fojin |
| `story` | 佛經故事 | deerpark |
| `highlight` | 精華教授/名句 | deerpark |
| `cite` | 標準引用；`--line/--urn` 給出行首/URN/BibTeX/RIS/CSL | 本地 + fojin |
| `revision` | CBETA 校訂考證（行首／編號／修訂字詞） | revisiondb.cbeta.org |
| `catalog` | DILA 目錄規範（譯者/年代/同本異譯/梵藏經名）；`--catalogs` 查本地歷代目錄 | authority.dila.edu.tw ＋ 本地 |
| `sanskrit` | GRETIL 梵文校本（IAST 原語言，可指定版本／`--grep`） | gretil.sub.uni-goettingen.de |
| `doctor` | 環境自檢（8 項） | 全部 |

## 輸出規範（SKILL.md 中約束 Agent）

1. 引文逐字來自檢索結果，保持繁體原樣，不改字、不省略、不自行加標點。
2. 出處優先使用 `source`/`verify` 返回的 `citation`，如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`。
3. `verify`：`verbatim: false` 必須明說「fojin 已收錄藏經中未逐字命中」，不得當作經文引用；`cite_matched: false` 要糾正出處；行首 `_p` 行號會額外做行級比對。
4. `commentaries`：必須聲明覆蓋不完整、`tier` 是質檢檔次不是注疏水平、`same_as` 是同一部書的異版、注文不是經文。
5. `parallels`：空結果只說「該卷暫無對齊」，不能推斷「此經無平行文」；保留原語言。
6. 檢索不到就如實說未找到，絕不憑記憶編造引文；區分經文原文與 deerpark 的 AI 導讀。
7. `revision`：「修訂前」僅供異文比對，現行正文以「修訂後」為準。
8. `catalog` 與 `--catalogs`：目錄／音義／校勘著錄不是經文，譯者與同本異譯判斷須引著錄原文，並與現代學術爭議分開。
9. `sanskrit`：保留梵文 IAST 原語言，標【原文·梵文】，凡言「梵本作……」須註明校本（std／Vaidya 略本／廣本）。

## 切換規則

- `source`：本地逐字 → CBETA `find_source` 補頁碼；CBETA 不可用 → 本地出處（無頁碼）；本地未命中 → deerpark 全文檢索（標注未校驗）。
- `verify`：本地 + fojin；fojin 不可用 → 只報本地並提示無法全庫核驗。
- `read`：deerpark → 本地 `经文/` → fojin `read_passage`。
- `info/title/toc`：deerpark → 本地 `catalog.tsv`。
- `dict`：deerpark 五部 → fojin 39 部。
- `parallels/commentaries/entity`：依賴 fojin，不可用時明確報錯退出（退出碼 1）。
- `revision/catalog/sanskrit`：需聯網；`revision`／`sanskrit` 成功結果亦寫入 `~/.cache/fodian/fojin/`（`.html`）；`catalog --catalogs` 的本地目錄著錄離線仍可用。
- 緩存：fojin 成功響應寫入 `~/.cache/fodian/fojin/`；`FODIAN_CACHE_DIR` 改目錄、`FODIAN_CACHE_TTL` 改 TTL（秒）、`FODIAN_NO_CACHE=1` 或全局 `--no-cache` 關閉。
- 環境變量：`CBETA_HOME`（本地經庫路徑）、`FOJIN_MCP_URL`（fojin MCP 地址）。

## 目錄結構

```
fodian/
├── SKILL.md                      Skill 入口：四後端表、決策樹、輸出規範、切換規則
├── README.md                     繁體中文說明
├── README.en.md                  英文說明
├── LICENSE
├── install.sh                    安裝腳本
├── requirements.txt              Python 依賴（requests、aiohttp）
├── CHANGELOG.md                  版本變更記錄
├── handbook/                     方法論與研究成果（不隨 install.sh 安裝）
│   ├── 佛典深度研究提示詞參考_v4.5.md
│   └── 研究成果/                  18 份深度研究報告＋總目錄（自包含 HTML）
│       └── index.html            總目錄入口，相對連結串連各報告
├── .github/workflows/selftest.yml  定時回歸（push 跑離線、每週一跑線上，監測 CBETA/deerpark/fojin 變化）
├── references/
│   ├── canon_codes.md            CBETA 官方完整藏經代碼表（41 個代碼、略符、紙本資訊）
│   ├── cbeta_endpoints.md        CBETA API 端點
│   ├── citation_format.md        標準引用格式
│   ├── deerpark_endpoints.md     deerpark 全端點
│   ├── deerpark_recipes.md       deerpark 組合用法
│   ├── fojin_mcp.md              fojin MCP 9 個工具、字段、覆蓋邊界
│   ├── local_library.md          本地經庫結構、重建與更新
│   └── scholarly_sources.md      校訂考證、目錄規範、梵文校本與校勘清單
└── scripts/
    ├── fodian.py                 統一 CLI（18 個子命令）
    ├── cbeta_api.py              CBETA API 封裝（緩存、重試、限流）
    ├── selftest.py               回歸測試（51 項，支援 --offline 27 項）
    ├── build_library.py          從零下載 CBETA XML 建本地經庫
    └── data/
        ├── s2t.txt               簡→繁字表（OpenCC 首候選，按 CBETA 用字校正）
        ├── s2t_phrases.txt       簡→繁詞組例外表（1058 條，最長匹配）
        └── variants.txt          異體字等價表（20 字／8 組，與 deerpark 互通對齊）
```

## 佛典深度研究提示詞參考（配套方法論）

`fodian` 負責**取證**：查原文、核出處、做引用。配套的《佛典深度研究提示詞參考》負責**方法與紀律**：何時用哪條提示詞、如何分層、交付前如何自查。兩者配套但互不依賴。

> **v4.5（三冊合一．地理圖志增補版）｜2026-12-18**　宗旨「深入經藏智慧如海」；願景「中華文化全景呈現」。引用示例採 `CBETA 2026.R3`。
>
> 全文：[倉庫 handbook/](handbook/佛典深度研究提示詞參考_v4.5.md)｜[GitHub 直接開啟](https://github.com/vlgba/fodian/blob/main/handbook/佛典深度研究提示詞參考_v4.5.md)。手冊僅存於倉庫，**不隨 `install.sh` 安裝**。

### 手冊結構

| 部分 | 節次 | 用途 |
|---|---|---|
| 參考正文 | 1–11 | 直接複製與查表：引擎段、提示詞庫、失敗速查、變數表、交付規範、工作流、追問句式、校驗閘門、命令速查 |
| 解讀與標準 | 12–20 | 設計理由、正確性判斷、常見誤用與回補方法 |
| 地理圖志附錄 | 21 | 志書分類、四山志、地名異寫、檢索命令與補問（不計入提示詞條數） |

### 六重次第：選提示詞的快速索引

| 重 | 名稱 | 核心動作 | 代表提示詞 |
|---:|---|---|---|
| 一 | 識藏 | 知經號、譯者、卷數、部類、目錄 | A1、F1、B3 |
| 二 | 通文 | 逐字讀原文、釋名相、斷句義 | B1、B2、D3 |
| 三 | 達義 | 立骨架、會通宗義、辨異同 | C1、C2、C3、A2、A3、F2 |
| 四 | 證成 | 核引文、辨歸屬、對讀平行文 | D1、D2、D3 |
| 五 | 成器 | 建庫、建站、維護、教學與互引 | A1、E1、E2、G1–G4、I1 |
| 六 | 如海 | 全景呈現、分層共享、場景與治理 | H1–H4、I2、I3 |

前四重是「深入經藏」，後兩重是「智慧如海」。**27 條提示詞**分九組：A 文獻庫與目錄學、B 經典解讀、C 思想體系、D 考辨與對讀、E 轉化與教學、F 研究與數據、G 站點運營、H 如海呈現、I 地理圖志。

### 三十秒上手

公式：`〔填好變數的任務〕＋〔輸出結構〕＋〔引擎段〕＋〔交付閘門〕`

1. 選定六重次第與提示詞編號；涉及聖地、寺院、區域者，加查第 21 節附錄。
2. 替換 `{{ }}`；不確定經號，先跑 `fodian title "書名"`。
3. 正式交付貼「完整版」引擎段（12 條規則），日常問答用「簡版」；先出骨架與材料清單，確認後再填內容。
4. 交付前逐項過第 9 節「校驗閘門 16 問」。

常見組合：導讀一部經 `B3 → B1 → E1 → D2 抽核`；祖師思想 `C1 → C2 → D2 → A2`；聖地名山 `I1 → I2 → I3 → G2 待核`。

### 與 fodian 的銜接：核驗狀態用語

工具輸出如何表述，手冊有統一規定（與上節「輸出規範」互補）：

| 狀態 | 可以這麼說 | 不可以這麼說 |
|---|---|---|
| 逐字命中且出處相符 | 「在指定文本逐字命中」 | 「因此一定是作者親撰」 |
| 逐字命中但出處不符 | 「引文有據，指定出處不符」 | 「這句是偽句」 |
| 未逐字命中 | 「本次已收錄語料未逐字命中，待考」 | 「歷史上沒有」「一定是後人編的」 |
| 只有語義或近似結果 | 「可作追查線索」 | 「已證實原文」 |
| 離線或服務不可用 | 「本次僅完成本地核驗」 | 「已完成全藏核驗」 |

### 交付閘門與最小循環

交付前 16 問分三組：**1–8 共通證據與方法**（逐字、分層、未找到如實標、統計口徑、邊界聲明）、**9–12 站點專用**（狀態與內容一致、互引可達）、**13–16 宗旨共享與治理**（可回溯、授權與隱私）；地理類另依第 21.5 節五點補問。

若不想一次讀完整冊，記住這個循環即可：**定對象 → 取原文 → 做分層 → 核證據 → 立解釋 → 寫邊界 → 再發布**。它適用於一句名句考辨，也適用於一部經、一個宗派或整個站群；差別只在規模與批次，不在證據標準。

### 研究成果導覽（方法論的實際範例）

手冊給方法，[研究成果/](handbook/研究成果/index.html) 給示範：18 份自包含 HTML 報告，把上述六重次第與核驗紀律實際走過一遍。每份皆設「義理深度解讀」專章，以佛教學者視角發掘核心教義與思想史定位，並以本地 CBETA 經庫與官方資料為第一手語料逐字核驗引文。

| 組 | 主題 | 份數 | 範圍 |
|---:|---|---:|---|
| 01 | 佛典藏經 | 7 | 大正藏、卍續藏、大藏經補編、藏外佛教文獻、漢譯南傳、國家圖書館善本、歷代藏經補輯 |
| 02 | 新編文獻與史料專題 | 4 | 佛教史料學、正史佛教資料類編、北朝佛教石刻拓片、中國佛寺志 |
| 03 | 近代佛學著作集 | 6 | 太虛大師全集（含初稿對照）、印順、呂澂、演培與諦觀（同一作者的不同編本） |
| 04 | 壓軸 · CBETA 選集 | 1 | 補遺、校訂、還譯、會集四種類型的實驗性選集 |

報告僅存於倉庫，**不隨 `install.sh` 安裝**；全部為自包含 HTML，以相對連結串連，離線亦可逐篇開啟。報告中少數外部 URL 僅為正文參考連結，非執行期依賴；所引 CBETA 經文之版權與使用條件依 [CBETA 官方說明](https://www.cbeta.org/) 為準。

## 配套技能與 MCP

fodian 專注「查原文、核出處、做引用」，可與下列技能互補使用（各自獨立安裝，互不依賴）：

| 技能 | 定位 | 安裝 |
|---|---|---|
| `dharmamitra` | 藏/梵/漢/巴經典翻譯、平行文檢索、校勘與 OCR（DharmaMitra / DharmaNexus 公開 API） | `git clone https://github.com/dharmamitra/dharmamitra-skills`，複製 `skills/dharmamitra` 到技能目錄 |
| `buddhism` | 寧瑪派中觀/空性等主題知識地圖與正確性錨點（配 `buddhist-texts` 檢索服務） | `git clone https://github.com/BuddhismAI/buddhist-agent-skills`，複製 `skills/buddhism` 到技能目錄 |

如客戶端支持 MCP，可把 fojin 與 buddhist-texts 註冊為原生 MCP（`~/.workbuddy-ai/mcp.json`）：

```json
{
  "mcpServers": {
    "fojin": { "type": "streamableHttp", "url": "https://mcp.fojin.ai/mcp" },
    "buddhist-texts": { "type": "streamableHttp", "url": "https://api.shuiyue.ai/mcp" }
  }
}
```

保存後需在連接器管理頁對新增伺服器點「信任」才會生效。

## 數據來源與致謝

- **CBETA 中華電子佛典協會**（<https://cbeta.org>）：大藏經底本與 API，經文 CC BY-NC-SA 3.0 TW。
- **deerpark.app**（<https://deerpark.app>）：公開 API、AI 導讀、辭典與閱讀連結。
- **FoJin 佛津**（<https://github.com/xr843/fojin>，Apache-2.0）：公開 MCP 服務（引文核驗、平行文、經注對讀、知識圖譜、辭典）。
- **OpenCC**（Apache-2.0）：簡繁對照表來源。
- **shiwuxiu/cbeta-skill**（MIT）：`scripts/cbeta_api.py` 來源。

本倉庫只包含檢索工具與文檔，不包含任何經文原文；查詢會按需發往 CBETA / deerpark / fojin 的公開接口，敏感材料請勿使用在線功能。
