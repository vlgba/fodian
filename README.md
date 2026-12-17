# fodian — 佛典統一檢索 Skill

> 一個入口，四層後端，統一輸出。默認先本地精確檢索，再聯網補頁碼、核驗與導讀，失敗自動降級。

`fodian` 是面向漢文大藏經（並延伸至巴利/藏文平行文）的 Agent Skill，適用於 WorkBuddy / Claude Code 等支持 `SKILL.md` 的環境。把「這句話出自哪部經」「是不是偽經」「歷代注疏怎麼講」「心經的藏文平行文是什麼」等需求收斂成一組統一 CLI 子命令，輸出可直接引用的 CBETA 標準格式。

## 四層後端

| 後端 | 角色 | 何時使用 | 數據規模 |
|---|---|---|---|
| 本地經庫 `~/佛经库` | 逐字精確、離線可用 | `source` / `search` / 離線 `read` | CBETA XML P5，5039 部，繁體 |
| CBETA API `cbdata.dila.edu.tw` | 學術引用（冊/頁/欄/行） | `source` 在線校驗頁碼 | CBETA 2026.R3 |
| deerpark.app 公開 API | 經題、元數據、AI 導讀、辭典、故事、名句、Markdown 經文 | `info/title/toc/read/dict/story/highlight` | 4303 部 + 衍生內容 |
| fojin MCP `mcp.fojin.ai` | 全庫引文核驗、跨藏平行文、經注對讀、知識圖譜、39 部辭典、語義檢索 | `verify/parallels/commentaries/entity/cite --line/search --fojin/dict --fojin` | 11,600+ 文本，660+ 源，免密鑰 |

## 核心特性

- **離線優先**：斷網自動降級到本地經庫；`source` / `search` / `read` / `verify`（本地部分）仍可用。
- **逐字校驗**：引文一律來自檢索結果，保持繁體原樣，不改字、不省略、不自動加標點。
- **引文核驗**：`verify` 同時查本地 5039 部與 fojin 全庫，能區分「引文為真但出處錯」「行號不對」「藏經中不存在」；支持 `--file` 整篇逐句核驗。
- **跨藏平行文**：`parallels` 查漢↔巴↔藏對齊（心經、維摩詰、法華、小品般若、阿含↔尼柯耶、法句經等）。
- **經注對讀**：`commentaries` 返回歷代注家對某句經文的注疏，並強制聲明覆蓋邊界。
- **標準引用**：`cite --line` 直接產出 CBETA 行首、URN、BibTeX / RIS / CSL-JSON。
- **簡繁通吃**：詞組例外表（1058 條）+ 字表（3882 對，按 CBETA 用字校正）離線轉換，檢索時簡繁兩種寫法合併去重。
- **多後端降級**：`read` deerpark → 本地 → fojin；`dict` deerpark → fojin；在線請求 7–20 秒超時、429/5xx 自動重試一次。
- **結果緩存**：fojin 成功結果落盤 `~/.cache/fodian/fojin/`（TTL 30 天），重復核驗秒回，斷網命中緩存仍可用；`--no-cache` 或 `FODIAN_NO_CACHE=1` 可強制刷新。

## 安裝

```bash
git clone https://github.com/vlgba/fodian.git
bash fodian/install.sh                      # 默认装到 ~/.workbuddy-ai/skills/fodian
# 或指定目录：bash fodian/install.sh ~/.claude/skills/fodian
```

依賴：Python 3.8+，`pip install requests aiohttp`（僅 CBETA 後端需要；deerpark/fojin 用標準庫 urllib）。
本地逐字檢索優先用 `rg`，沒有則用 `grep`，都沒有則退回純 Python 遍歷（Windows 可用）。

### 本地經庫（可選，但強烈建議）

默認路徑 `~/佛经库`，可用環境變量 `CBETA_HOME` 覆蓋。結構見 [`references/local_library.md`](references/local_library.md)：

```
~/佛经库/
├── cbeta-xml/             CBETA 官方 XML P5（约 2.0G）
├── 经文/                   5039 部干净繁体文本（约 774M）
├── catalog.tsv            全库总目录（部类/经号/经名/译者/卷数/路径/字数）
└── 工具/cbeta_gaiji/       生僻字对照表
```

### 自檢

```bash
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py --version
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py doctor
python3 ~/.workbuddy-ai/skills/fodian/scripts/selftest.py            # 28 项回归测试（含在线与缓存）
python3 ~/.workbuddy-ai/skills/fodian/scripts/selftest.py --offline  # 仅离线/本地（15 项）
```

## 快速開始

```bash
F="python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py"

# 1. 一句话出自哪部经（本地逐字 → CBETA 补页码 → deerpark 链接）
$F source "应无所住而生其心"

# 2. 核验引文真伪与出处（fojin 全库 + 本地）；核对所给引用与行号
$F verify "應無所住而生其心"
$F verify "應無所住而生其心" --cite T08n0235_p0749c22
$F verify --file article.txt            # 整篇逐句核验

# 3. 全文检索（--fojin 同时做全库语义检索）
$F search "众生皆有佛性" --canon T --limit 8
$F search "如来藏" --fojin

# 4. 跨藏平行文 / 历代注疏 / 知识图谱
$F parallels T0251 --limit 5
$F commentaries "應無所住而生其心" --limit 10
$F entity "龍樹"

# 5. 阅读与认识一部经
$F read T0235 --juan 1
$F info T0251
$F toc T0262
$F title "心经"

# 6. 辞典 / 故事 / 名句
$F dict "如來藏"            # deerpark 五部
$F dict "般若" --fojin      # fojin 39 部
$F story "布施"
$F highlight "空"

# 7. 标准引用（经号 / 行级 BibTeX / RIS / CSL）
$F cite T0235
$F cite --line T08n0235_p0749c22
$F cite --line T08n0235_p0749c22 --format bibtex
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
| `info` | 一部經的元數據與 AI 導讀 | deerpark → 本地 |
| `title` | 按經題/別名/譯者搜經號 | deerpark → 本地 |
| `toc` | 目錄（品/卷） | deerpark |
| `dict` | 名相辭典（五部；`--fojin` 39 部） | deerpark → fojin |
| `story` | 佛經故事 | deerpark |
| `highlight` | 精華教授/名句 | deerpark |
| `cite` | 標準引用；`--line/--urn` 給出行首/URN/BibTeX/RIS/CSL | 本地 + fojin |
| `doctor` | 環境自檢（7 項） | 全部 |

## 輸出規範（SKILL.md 中約束 Agent）

1. 引文逐字來自檢索結果，保持繁體原樣，不改字、不省略、不自行加標點。
2. 出處優先使用 `source`/`verify` 返回的 `citation`，如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`。
3. `verify`：`verbatim: false` 必須明說「fojin 已收錄藏經中未逐字命中」，不得當作經文引用；`cite_matched: false` 要糾正出處；行首 `_p` 行號會額外做行級比對。
4. `commentaries`：必須聲明覆蓋不完整、`tier` 是質檢檔次不是注疏水平、`same_as` 是同一部書的異版、注文不是經文。
5. `parallels`：空結果只說「該卷暫無對齊」，不能推斷「此經無平行文」；保留原語言。
6. 檢索不到就如實說未找到，絕不憑記憶編造引文；區分經文原文與 deerpark 的 AI 導讀。

## 降級規則

- `source`：本地逐字 → CBETA `find_source` 補頁碼；CBETA 不可用 → 本地出處（無頁碼）；本地未命中 → deerpark 全文檢索（標注未校驗）。
- `verify`：本地 + fojin；fojin 不可用 → 只報本地並提示無法全庫核驗。
- `read`：deerpark → 本地 `经文/` → fojin `read_passage`。
- `info/title/toc`：deerpark → 本地 `catalog.tsv`。
- `dict`：deerpark 五部 → fojin 39 部。
- `parallels/commentaries/entity`：依賴 fojin，不可用時明確報錯退出（退出碼 1）。
- 緩存：fojin 成功響應寫入 `~/.cache/fodian/fojin/`；`FODIAN_CACHE_DIR` 改目錄、`FODIAN_CACHE_TTL` 改 TTL（秒）、`FODIAN_NO_CACHE=1` 或全局 `--no-cache` 關閉。
- 環境變量：`CBETA_HOME`（本地經庫路徑）、`FOJIN_MCP_URL`（fojin MCP 地址）。

## 目錄結構

```
fodian/
├── SKILL.md                      Skill 入口：四后端表、决策树、输出规范、降级规则
├── README.md
├── LICENSE
├── install.sh                    安装脚本
├── .github/workflows/selftest.yml  定时回归（push + 每周一，监测 CBETA/deerpark/fojin 变化）
├── references/
│   ├── canon_codes.md            藏经代码（部类代号）
│   ├── cbeta_endpoints.md        CBETA API 端点
│   ├── citation_format.md        标准引用格式
│   ├── deerpark_endpoints.md     deerpark 全端点
│   ├── deerpark_recipes.md       deerpark 组合用法
│   ├── fojin_mcp.md              fojin MCP 9 个工具、字段、覆盖边界
│   └── local_library.md          本地经库结构、重建与更新
└── scripts/
    ├── fodian.py                 统一 CLI（15 个子命令）
    ├── cbeta_api.py              CBETA API 封装（缓存、重试、限流）
    ├── selftest.py               回归测试（28 项，支持 --offline）
    ├── build_library.py          从零下载 CBETA XML 建本地经库
    └── data/
        ├── s2t.txt               简→繁字表（OpenCC 首候选，按 CBETA 用字校正）
        └── s2t_phrases.txt       简→繁词组例外表（1058 条，最长匹配）
```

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
