---
name: fodian
description: 佛典統一檢索與版本考證（本地大藏經 + CBETA + deerpark + fojin + CBETA 校訂考證 + DILA 目錄規範 + GRETIL 梵文校本）。當用戶問佛經原文、某句話出自哪部經、經題/譯者/卷數、同本異譯與目錄著錄、不同譯本差異與梵文對照、某部經講什麼、佛學名相解釋、佛經故事、名句教授、標準 CBETA 引用格式、校訂異文、引文真偽核驗（這句是不是偽經/出處對不對）、跨藏平行文（漢巴藏對照）、歷代注疏怎麼說、佛教人物/寺院/宗派時使用。默認離線本地逐字檢索 5039 部經，聯網時自動補充 CBETA 冊頁欄行頁碼、deerpark 導讀/辭典、fojin 的全庫引文核驗與跨藏平行文，以及校訂考證、目錄規範、梵文校本；網絡不可用時自動切換到本地。Use for Chinese Buddhist canon / CBETA / Tripitaka / sutra quote source lookup, quote verification, textual variants, catalogue records, Sanskrit parallels, commentaries, reading, dictionary, citation.
---

# fodian — 佛典統一檢索

一個入口，四層主後端 ＋ 三項考證輔助源，統一輸出。**默認先本地精確檢索，再聯網補頁碼、核驗與導讀，失敗時自動切換。**

| 後端 | 角色 | 何時用 | 數據 |
|---|---|---|---|
| 本地經庫 `~/佛经库` | 逐字精確、離線可用 | 所有「找原文 / 找出處 / 搜詞」 | CBETA XML P5，5039 部，繁體 |
| CBETA API `cbdata.dila.edu.tw` | 學術引用（冊/頁/欄/行） | `source` 在線校驗、簡繁轉換 | CBETA 2026.R3 |
| deerpark.app 公開 API | 經題、元數據、AI 導讀、辭典、故事、名句、Markdown 經文 | `info/title/toc/read/dict/story/highlight` | 4,303 部全文；4,267 部導讀（19,306 篇） |
| fojin MCP `mcp.fojin.ai` | 全庫引文核驗、跨藏平行文、經注對讀、知識圖譜、39 部辭典、語義檢索 | `verify/parallels/commentaries/entity/dict --fojin/search --fojin` | 11,600+ 文本，660+ 源，免密鑰 |
| **輔助** CBETA 校訂考證資料庫 | 校訂前／後異文、依據本、修訂類型 | `revision <行首|編號>` / `--query-text` | revisiondb.cbeta.org |
| **輔助** DILA 佛經目錄規範資料庫 | 譯者、年代、同本異譯、梵藏經名、底本 | `catalog <經號|規範碼|經名> [--catalogs]` | authority.dila.edu.tw ＋ 本地歷代目錄 |
| **輔助** GRETIL 梵文語料庫 | 梵文校本（IAST 原語言） | `sanskrit [heart] [--edition ...] [--grep ...]` | 標準略本、Vaidya 1961 廣／略本 |

腳本：`scripts/fodian.py`（依賴：Python 3 + `requests`、`aiohttp`；deerpark/fojin 用標準庫 urllib）。
安裝路徑由 `install.sh` 動態判定：優先 `~/.workbuddy/skills/fodian`，舊 `~/.workbuddy-ai/skills/fodian` 僅作向後相容；亦可用 `FODIAN_HOME` 指定。指令可用絕對路徑 `python3 "<安裝目錄>/scripts/fodian.py" ...`；安裝目錄可用 `bash "<安裝目錄>/install.sh" --print-target` 或 README 的動態定位片段取得。

## 決策樹：先跑什麼

1. **一句話出自哪部經** → `source "<句子>"`（最常用；自動簡→繁、本地命中、CBETA 補頁碼、deerpark 連結）
2. **這句話是真的嗎 / 出處對不對 / 是不是偽經** → `verify "<句子>" [--cite T0235] [--juan 1]`（fojin 全庫逐字 + 本地經庫；`--cite` 也接受行首 `T08n0235_p0749c22`，會自動歸一化為經號；引文為真但出處錯會明確指出）；**整篇文章逐句核驗** → `verify --file article.txt [--max-sentences 40]`
3. **主題/關鍵詞檢索** → `search "<詞>" [--canon T] [--limit 8]`；加 `--fojin` 同時做全庫語義檢索（「哪部經講到…」）
4. **讀經文** → `read T0235 [--juan 1] [--max-chars 12000]`（deerpark Markdown，斷網讀本地）
5. **認識一部經** → `info T0235`（經名/譯者/卷數/字數/AI 導讀＋逐卷導讀）→ `toc T0235`（品目）。只看某卷導讀：`info T0001 --juan 3`；控制呈現篇數：`--limit 20`。逐卷導讀同屬 AI 生成，須標「AI 導讀」。
6. **知道經名找經號** → `title "金剛經"`（支持簡體、拼音縮寫 `jgj`）
7. **解釋佛教名相** → `dict "如來藏"`（deerpark 五部）；`dict "如來藏" --fojin`（fojin 39 部辭典，條目更多）
8. **找故事 / 名句** → `story "布施"` / `highlight "空"`
9. **只要標準引用** → `cite T0235`；需要行級引用/BibTeX/RIS/CSL → `cite --line T08n0235_p0749c22 [--format bibtex|ris|csl|all]` 或 `cite --urn fojin:cbeta/T0235.1`（fojin）
10. **跨藏平行文（漢↔巴↔藏）** → `parallels T0251 [--juan 1]`（如心經、維摩詰、法華、小品般若、阿含↔尼柯耶、法句經）
11. **歷代注疏怎麼說** → `commentaries "應無所住而生其心" [--limit 20]`（fojin 經注對齊）
12. **人物/寺院/經典/宗派** → `entity "龍樹"`
13. **版本校訂／異文／咒語異讀** → `revision T08n0251_p0848c22`（亦可給編號 `revision 36820` 或 `revision --query-text 僧莎`）；注意「修訂前」非現行正文
14. **目錄著錄／譯者年代／同本異譯／梵藏經名** → `catalog T0250 [--catalogs]`（`--catalogs` 另查本地《開元釋教錄》《一切經音義》等著錄原文）
15. **梵文校本對照** → `sanskrit heart --edition std|vaidya-short|vaidya-long [--grep "rūpānna"]`；`--list` 列內建版本，`--url` 指定任意 GRETIL 檔
16. **環境是否正常 / 自檢** → `doctor`；回歸測試 `python3 scripts/selftest.py [--offline]`；版本 `--version`

所有子命令加 `--json` 輸出結構化結果。經號可寫 `T0235`、`T08n0235`、`cbeta:T0235`。

## 硬性輸出規範

1. **引文必須逐字來自檢索結果**，保持繁體原樣，不改字、不省略、不自行加標點。用戶用簡體提問時，先按工具返回的繁體原文檢索與引用。
2. **出處格式**：優先直接使用 `source`/`verify` 返回的 `citation`（含 CBETA 版本、冊、經號、頁欄行），例如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA 2026.R3, T08, no. 0235, p. 0749c22)`。
   離線時只有《經名》（CBETA T0235），要說明「未聯網校驗頁碼」。
3. **附閱讀連結**：`https://deerpark.app/cbeta/{work_id}`（fojin 連結可用 `reader_url`）。
4. **區分來源層級**：`【原文】`是經文；`【AI 導讀】`、`explanation`、`summary` 是 deerpark 的 AI 生成內容；`commentaries` 返回的 `note` 是**注文**，不是經文。轉述時必須標注「AI 導讀/解讀」或「某家注疏」，不得混作經文。
5. **檢索不到就如實說未找到**，可建議換繁體/換關鍵詞，絕不憑記憶編造引文。`source` 返回 `verified_local: false` 時要提示「未逐字校驗」。
6. 同名經有多個譯本時（如《心經》T0250/T0251），注明是哪個經號、譯者。
7. **`verify` 規則**：
   - `verbatim: true` 且 `bucket: exact` → 可說「fojin 全庫逐字命中」；若同時給了 `--cite` 且 `cite_matched: false`，必須說明「引文為真，但不在所給出處」並給出正確出處。fojin 只核對到經號/卷級；給行首（`_p` 行號）時腳本會額外比對命中行號，`line_matched: false` 要說明「經號對、行號不對」。
   - `verbatim: false`（`absent`）→ 明確說「fojin 已收錄藏經中未逐字命中」，可給 `closest` 作線索；**不得把它當經文引用**。可提醒「短句在經中多處出現，`cite_matched` 才是出處依據」。
   - 離線/fojin 不可用 → 只能報本地結果，並說明「無法判斷整部藏經中是否存在」。
8. **`parallels` 規則**：空結果要說明「該卷暫無可用的跨藏平行對齊」（fojin 只覆蓋部分經），不能推斷「此經無平行文」；平行文原文保留原語言（bo/pi/sa/zh），不要擅自翻譯後當原文。
9. **`commentaries` 規則**：必須聲明邊界——fojin 經注對齊覆蓋不完整，未出現的注家只表示數據裡沒有；`tier` A/B/C 是對齊質檢檔次，不是注疏水平；`same_as` 表示同書異版，不能算兩家；`total > 顯示數` 要寫明「共 N 家，呈現 M 家」；`matched: false` 時說「fojin 現有經注數據的經裡沒有這句」，不要說「歷代無人注過」。
10. **`entity` 規則**：知識圖譜只作人物/寺院/經典/宗派的線索，不能當經文證據。
11. **`verify --file` 規則**：報告「共 N 句、檢查 M 句、命中/近似/未命中各多少」；未命中句不得當作經文引用；提醒「未命中只表示 fojin 已收錄藏經中沒有，不代表一定不是佛說」。
12. **`cite --line` 規則**：輸出 `plain` 或 BibTeX/RIS/CSL 時逐字使用 fojin 返回值，不要自行拼 URL。
13. **版本考證分層規則**（v2.1）：
    - `revision` 的「修訂前」是**校訂前讀法**，只能作異文比對；引用現行 CBETA 正文以「修訂後」為準。
    - `catalog` 與 `--catalogs` 返回的是**目錄／音義／校勘文獻**，不是經文；譯者與同本異譯的判斷要引著錄原文，並與現代學術爭議（如《心經》成立方向、羅什譯者歸屬）分開陳述。
    - `sanskrit` 返回的是**梵文原語言（IAST）**，標【原文·梵文】，不可把漢譯或自譯當梵文；凡言「梵本作……」必須註明校本（std / Vaidya 略本 / Vaidya 廣本），不得推為唯一梵文讀法。做梵漢對照時先看字序與否定詞，勿凭記憶倒置。
    - 大部般若增益文溯源：用 `search` 在 T0223／T1509／T0220 逐字回查，並用 `source` 補頁碼；查無逐字原文時如實說「未找到」。
14. 結尾可簡短標注來源（如「來源：本地經庫 + CBETA API + fojin MCP + CBETA 校訂考證 + DILA 目錄規範 + GRETIL」）。

## 切換規則（腳本已內置，無需手工處理）

- `source`：本地逐字命中 → CBETA `find_source` 補頁碼；CBETA 不可用 → 本地出處（無頁碼）；本地未命中 → deerpark 全文檢索 `/api/search/fulltext`（原典優先排序、按經號去重，標注未校驗）。
- `verify`：本地逐字 + fojin 全庫；fojin 不可用 → 只報本地並提示無法全庫核驗。`--file` 模式按句切分（每句 ≥4 漢字），並發 3 路調用 fojin，默認最多 40 句。
- `read`：deerpark Markdown 優先 → 失敗讀本地 `经文/` 文件 → 仍無則用 fojin `read_passage`。
- `info/title/toc`：deerpark 優先 → 失敗用本地 `catalog.tsv` 兜底。
- `dict`：deerpark 五部優先 → 失敗回落 fojin 39 部；`--fojin` 直接用 39 部。
- `search --fojin`：本地結果照常返回，fojin 失敗只加提示。
- `parallels/commentaries/entity`：依賴 fojin，不可用時明確報錯退出（退出碼 1）。
- `revision/catalog/sanskrit`：需聯網；`revisiondb.cbeta.org` 需瀏覽器式 `User-Agent` / `Accept`（避免 Mod_Security 406）；`sanskrit` 與 `revision` 成功結果寫入 `~/.cache/fodian/fojin/`（後綴 `.html`，受 `--no-cache` 與 `FODIAN_CACHE_TTL` 控制）；失敗時明確報連線失敗，不偽造校訂或梵文內容。`catalog --catalogs` 的本地目錄著錄部分離線仍可用。
- 在線請求均有 7–20 秒超時（fojin 遇 429/5xx 自動重試一次），失敗只在 stderr 打 `[warn]`，不阻塞主結果。
- fojin 成功結果寫入本地磁盤緩存 `~/.cache/fodian/fojin/`（默認 TTL 30 天）：同一引文/查詢第二次直接秒回，**斷網時命中緩存仍可返回**。需要最新結果時加全局參數 `--no-cache`（寫在子命令前，如 `fodian.py --no-cache verify ...`）或設 `FODIAN_NO_CACHE=1`；可用 `FODIAN_CACHE_DIR`、`FODIAN_CACHE_TTL`（秒）調整。
- 本地庫位置可用環境變量 `CBETA_HOME` 覆蓋（默認 `~/佛经库`）；fojin MCP 地址可用 `FOJIN_MCP_URL` 覆蓋（默認 `https://mcp.fojin.ai/mcp`）。
- 本地逐字檢索優先 `rg`，其次 `grep`，都不可用時退回純 Python 遍歷（Windows 可用）。
- 簡→繁轉換：詞組例外表 `scripts/data/s2t_phrases.txt`（1058 條，最長匹配，修正「云何→雲何」「迴向→迴向」等）+ 字表 `scripts/data/s2t.txt`（3882 對，按 CBETA 用字校正 眾→眾、為→為、偽→偽），離線可用；表缺失時才退回 CBETA `sc2tc`。
- 異體字互通：`scripts/data/variants.txt`（20 字／8 組，如 恆≡恒、缽≡鉢≡钵、於≡于、祇≡祗≡衹）。`search_variants` 會把簡、繁兩寫法再各自展開異體，多路檢索後合併去重（上限 32 種寫法），與 deerpark 2026-12 的互通行為對齊。因此查「恆河沙」與「恒河沙」、查「缽」與「鉢」本地召回一致。

## 參考文件

- `references/deerpark_endpoints.md` / `deerpark_recipes.md`：deerpark 全端點與組合用法
- `references/cbeta_endpoints.md` / `citation_format.md` / `canon_codes.md`：CBETA API 端點、引用格式、藏經代碼
- `references/fojin_mcp.md`：fojin MCP 9 個工具、參數、返回字段與覆蓋範圍
- `references/local_library.md`：本地經庫結構、重建與更新方法
- `references/scholarly_sources.md`：校訂考證、目錄規範、GRETIL 梵文校本、DILA 學術資源與校勘實務檢查清單
- 各子命令 `--help` 可看參數
