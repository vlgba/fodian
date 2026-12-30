# 變更記錄

本檔案記錄 fodian 的重要變更。版本號採 [語意化版本](https://semver.org/lang/zh-TW/)，格式參考 [Keep a Changelog](https://keepachangelog.com/zh-TW/1.1.0/)。

## [2.1.0] — 2026-12-23

### 新增
- 三項**考證輔助源**與對應子命令（總子命令 15 → 18）：
  - `revision`：CBETA 校訂考證資料庫（`revisiondb.cbeta.org`），支援行首、編號、`--query-text`；解析「修訂前／修訂後」、依據本、修訂類型、考證與日期，並強制標明「修訂前」非現行正文。
  - `catalog`：DILA 佛經目錄規範資料庫（`authority.dila.edu.tw/catalog/search.php`），取規範碼、譯者、年代、同本異譯（相關經典）、梵藏經名、底本與校對本、CBC@ 譯者歸屬研究連結；`--catalogs` 另查本地《開元釋教錄》《貞元新定釋教目錄》《一切經音義》《般若心經略疏小鈔》等著錄原文（離線仍可用）。
  - `sanskrit`：GRETIL 梵文校本（IAST 原語言），內建心經三系 registry（標準略本、Vaidya 1961 略本／廣本），支援 `--edition`、`--grep`、`--url`、`--list`；要求註明校本、不得把漢譯當梵文。
- `references/scholarly_sources.md`：輔助源端點、解析注意事項、DILA 多語對照／現代著作／辭典／臺大佛學書目入口、本地歷代目錄頁碼、版本校勘實務檢查清單。
- `SKILL.md`／`README.md`：後端表、決策樹、輸出分層規則、切換規則與子命令一覽同步更新。

### 變更
- `http_get` 支援自訂 headers、POST data 與 certifi 憑證包（修復 `authority.dila.edu.tw` 的 SSL 驗證失敗）；`emit` 的 `lines` 改為可選，JSON 輸出可直接呼叫。
- 考證輔助源成功結果寫入 `~/.cache/fodian/fojin/`（`.html`，受 `--no-cache` / `FODIAN_CACHE_TTL` 控制）。
- `scripts/cbeta_api.py`：`COMMON_WORK_PAGES` 中 T0250／T0251 的頁碼與譯者標註原本對調有誤，修正為 T0250（羅什，847c）、T0251（玄奘，848c）。
- `selftest.py`：回歸測試 45 → **51 項**（`--offline` 24 → **27 項**），新增三項輔助源在線檢查與離線降級檢查。

## [Unreleased] — 2026-12-20

### 變更
- 配套手冊更名為《佛典深度研究提示詞參考》，`handbook/` 內檔案改為 `佛典深度研究提示詞參考_v4.5.md`（v4.4 舊名已移除）。
- v4.5 卷首宗旨表述濃縮為「深入經藏智慧如海」，增列願景「中華文化全景呈現」；內容仍為 27 條提示詞、12 條引擎規則、16 項校驗閘門、5 種工作流、地理圖志附錄。
- README.md／README.en.md／CHANGELOG.md 的連結與說明同步更新。
- 因應 deerpark.app 2026-12 更新：`info` 改用新增的逐卷導讀 `juanSummaries`（4,267 部／19,306 篇），新增 `--juan`／`--limit`；`source` 全文回退由 `/api/v1/fts/works` 改用 `/api/search/fulltext`（原典優先排序），並按 workId 去重避免同經佔滿結果；deerpark 後端規模說明更新為「4,303 部全文、4,267 部導讀」。
- `deerpark_endpoints.md` 修正文件與實測的落差：dict 的 `suggest`／`lookup` 已做簡繁＋異體互通（非舊文件的「精確匹配、不轉換」）；全文檢索同。版本標示統一採 CBETA 最新發行版 `2026.R3`——deerpark 的 `source.version` 上游更新較慢（實測仍見 `R2`），文件範例與引用一律書寫 `R3`，舊版號視為落後值不作引用依據。
- 安裝路徑改為動態判定：`install.sh` 預設優先 `~/.workbuddy/skills/fodian`（WorkBuddy 現行路徑），舊 `~/.workbuddy-ai/skills/fodian` 僅作向後相容；可用 `FODIAN_HOME` 或第一個參數指定。README（中英）、SKILL.md、`references/local_library.md` 的路徑範例改為動態解析片段（`D=...`），不再寫死單一目錄。
- `fodian.py` 與 `selftest.py` 的 CLI 輸出、`--help`、錯誤訊息與註解全面轉為繁體；保留路徑常數（`佛经库`／`经文/`）、doctor JSON key、簡轉繁測試輸入與異體字對照範例原文，避免破壞功能與下游比對。
- `scripts/build_library.py` 的部類名對照表依 CBETA 官方《藏經代碼》表校正（`A` 趙城金藏、`B` 大藏經補編、`D` 國圖善本佛典等），與 `references/canon_codes.md` 一致；此前只修在本機技能副本，現回推上游。`references/deerpark_recipes.md` 同步辭典簡繁＋異體互通的描述。

### 新增
- `handbook/研究成果/`：收錄 18 份自包含 HTML 深度研究報告與總目錄（`index.html`），分四組（佛典藏經、新編文獻與史料、近代佛學著作集、CBETA 選集）；以相對連結串連，可離線逐篇開啟。移除總目錄的站點統計脚本，仓库版零外部載入依賴；與手冊同為倉庫專用，**不隨 `install.sh` 安裝**。README.md／README.en.md 的目錄樹與手冊節補上研究成果導覽與來源說明。
- `install.sh` 安裝時排除 `handbook/`，手冊僅留在倉庫，不進入技能目錄；腳本註解轉為繁體。
- `references/canon_codes.md` 換用 CBETA 官方《經文格式說明》完整藏經代碼表：41 個代碼，逐項列出典籍中英全名、略稱／別稱、校勘略符與紙本資訊，並收錄【CB】與 `-CB` 略符規則；修正舊表代碼對應錯誤（如 `P` 實為永樂北藏），使用示例改為本技能實際 CLI 語法。
- `scripts/data/variants.txt`：異體字等價表（20 字／8 組，如 恆≡恒、缽≡鉢≡钵、於≡于、祇≡祗≡衹），與 deerpark 2026-12 的互通行為對齊；`search_variants` 把簡、繁兩寫法再各自展開異體、多路檢索後合併去重（上限 32 種），離線查「恆河沙」與「恒河沙」、查「缽」與「鉢」召回一致。
- `selftest.py` 補 deerpark 回歸：異體展開、`info` 導讀與逐卷導讀（`--juan` 過濾）、`dict` 異體互通；另補 3 項 `install.sh` 路徑判定測試（預設解析、明確指定、`FODIAN_HOME`）、`verify --file` 批次核驗計數、doctor 項數與 JSON key 穩定性守護、2 項部類名映射測試（官方 41 代號全數覆蓋、相容代號與關鍵映射）。回歸測試由 28 項增至 **45 項**（`--offline` 由 15 增至 **24 項**）。CI 離線矩陣擴為 Python 3.8／3.10／3.12（3.8 釘住 `aiohttp<3.10`）。User-Agent 版本字樣統一由 `VERSION` 派生。
- `install.sh` 新增 `--print-target`（只印出解析後的目標目錄，不安裝），供文件與回歸測試使用。
- README.md／README.en.md 的測試項數（28→43、15→22）與 `doctor` 項數（7→8）同步更新為實測值。
- README.md 的手冊節擴充為方法論導覽：新增手冊結構、六重次第、27 條提示詞九組、三十秒上手、核驗狀態用語對照、16 問閘門分組與最小可靠研究循環；README.en.md 同步英文精簡版，並補上 GitHub 直接開啟手冊的連結。卷首另加入配套方法論的宗旨「深入經藏智慧如海」與願景「中華文化全景呈現」，並明確標示為手冊的定位、非工具本身宗旨（中英皆附前往手冊節的錨點連結）。
- `scripts/build_library.py` 的 `CANON_NAMES` 補齊 CBETA 官方其餘 15 個代號（AC／GJ／JM／JT／KZ／PN／Q／QC／R／SS／SX／SZ／TW／YN／Z），全表 41＋1（M1 為表外相容代號），避免日後重建時缺代號回退成原始代碼；此前僅修在舊技能副本，現回推上游。

## [2.0.0] — 2026-12-17

### 新增
- 第四層後端 **fojin MCP**（`mcp.fojin.ai`，免密鑰）：全庫引文核驗、跨藏平行文、經注對讀、知識圖譜、39 部辭典與語義檢索。
- 新子命令：`verify`（引文真偽與出處核驗，支援 `--cite` 與 `--file` 整篇逐句）、`parallels`（漢↔巴↔藏平行文）、`commentaries`（歷代注疏）、`entity`（人物／寺院／經典／宗派）。
- `cite --line`／`--urn`：行首級引用，可輸出 BibTeX、RIS、CSL-JSON。
- `dict --fojin`（39 部辭典）、`search --fojin`（全庫語義檢索）。
- fojin 結果磁碟快取（`~/.cache/fodian/fojin/`，TTL 30 天，可用 `FODIAN_CACHE_DIR`、`FODIAN_CACHE_TTL`、`FODIAN_NO_CACHE`／`--no-cache` 調整）。
- `scripts/selftest.py`：回歸測試（完整 28 項；`--offline` 15 項）。
- `scripts/build_library.py`：從 CBETA 官方 XML P5 從零建本地經庫。
- `install.sh`：一鍵安裝腳本。
- `references/fojin_mcp.md`：fojin MCP 端點、欄位與覆蓋邊界。
- `scripts/data/s2t_phrases.txt`：簡繁詞組例外表（1058 條）。
- `LICENSE`（MIT）、`requirements.txt`、`CHANGELOG.md` 與 GitHub Actions 回歸工作流。
- 文件全面改為繁體中文，並將「降級」統一改稱「切換」；新增英文說明 `README.en.md`。

### 變更
- `fodian.py` 子命令由 11 個增至 15 個；版本號輸出 `fodian 2.0.0`。
- `read` 新增第三層回退（deerpark → 本地 → fojin）；`dict` 預設 deerpark 五部、`--fojin` 39 部。
- CBETA 資料版本標示更新為 `2026.R3`。

## [1.0.0] — 2026-12-17

### 新增
- 初版：三層後端（本地經庫 `~/佛经库` + CBETA API + deerpark.app 公開 API）。
- 11 個子命令：`source`、`search`、`read`、`info`、`title`、`toc`、`dict`、`story`、`highlight`、`cite`、`doctor`。
- 離線逐字檢索 5039 部經、簡→繁本地對照表（3882 對）、標準 CBETA 引用格式輸出。
