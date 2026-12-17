---
name: fodian
description: 佛典统一检索（本地大藏经 + CBETA + deerpark + fojin）。当用户问佛经原文、某句话出自哪部经、经题/译者/卷数、某部经讲什么、佛学名相解释、佛经故事、名句教授、标准 CBETA 引用格式、引文真伪核验（这句是不是伪经/出处对不对）、跨藏平行文（汉巴藏对照）、历代注疏怎么说、佛教人物/寺院/宗派时使用。默认离线本地逐字检索 5039 部经，联网时自动补充 CBETA 册页栏行页码、deerpark 导读/辞典，以及 fojin 的全库引文核验、跨藏平行文、经注对读与 39 部辞典；网络不可用自动降级本地。Use for Chinese Buddhist canon / CBETA / Tripitaka / sutra quote source lookup, quote verification, parallels, commentaries, reading, dictionary, citation.
---

# fodian — 佛典统一检索

一个入口，四层后端，统一输出。**默认先本地精确检索，再联网补页码、核验与导读，失败自动降级。**

| 后端 | 角色 | 何时用 | 数据 |
|---|---|---|---|
| 本地经库 `~/佛经库` | 逐字精确、离线可用 | 所有「找原文 / 找出处 / 搜词」 | CBETA XML P5，5039 部，繁体 |
| CBETA API `cbdata.dila.edu.tw` | 学术引用（册/页/栏/行） | `source` 在线校验、简繁转换 | CBETA 2026.R3 |
| deerpark.app 公开 API | 经题、元数据、AI 导读、辞典、故事、名句、Markdown 经文 | `info/title/toc/read/dict/story/highlight` | 4303 部 + 衍生内容 |
| fojin MCP `mcp.fojin.ai` | 全库引文核验、跨藏平行文、经注对读、知识图谱、39 部辞典、语义检索 | `verify/parallels/commentaries/entity/dict --fojin/search --fojin` | 11,600+ 文本，660+ 源，免密钥 |

脚本：`scripts/fodian.py`（依赖：Python 3 + `requests`、`aiohttp`；deerpark/fojin 用标准库 urllib）。
路径均可用绝对路径 `python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py ...`。

## 决策树：先跑什么

1. **一句话出自哪部经** → `source "<句子>"`（最常用；自动简→繁、本地命中、CBETA 补页码、deerpark 链接）
2. **这句话是真的吗 / 出处对不对 / 是不是伪经** → `verify "<句子>" [--cite T0235] [--juan 1]`（fojin 全库逐字 + 本地经库；`--cite` 也接受行首 `T08n0235_p0749c22`，会自动归一化为经号；引文为真但出处错会明确指出）；**整篇文章逐句核验** → `verify --file article.txt [--max-sentences 40]`
3. **主题/关键词检索** → `search "<词>" [--canon T] [--limit 8]`；加 `--fojin` 同时做全库语义检索（「哪部经讲到…」）
4. **读经文** → `read T0235 [--juan 1] [--max-chars 12000]`（deerpark Markdown，断网读本地）
5. **认识一部经** → `info T0235`（经名/译者/卷数/字数/AI 导读）→ `toc T0235`（品目）
6. **知道经名找经号** → `title "金剛經"`（支持简体、拼音缩写 `jgj`）
7. **解释佛教名相** → `dict "如來藏"`（deerpark 五部）；`dict "如來藏" --fojin`（fojin 39 部辞典，条目更多）
8. **找故事 / 名句** → `story "布施"` / `highlight "空"`
9. **只要标准引用** → `cite T0235`；需要行级引用/BibTeX/RIS/CSL → `cite --line T08n0235_p0749c22 [--format bibtex|ris|csl|all]` 或 `cite --urn fojin:cbeta/T0235.1`（fojin）
10. **跨藏平行文（汉↔巴↔藏）** → `parallels T0251 [--juan 1]`（如心经、维摩诘、法华、小品般若、阿含↔尼柯耶、法句经）
11. **历代注疏怎么说** → `commentaries "應無所住而生其心" [--limit 20]`（fojin 经注对齐）
12. **人物/寺院/经典/宗派** → `entity "龍樹"`
13. **环境是否正常 / 自检** → `doctor`；回归测试 `python3 scripts/selftest.py [--offline]`；版本 `--version`

所有子命令加 `--json` 输出结构化结果。经号可写 `T0235`、`T08n0235`、`cbeta:T0235`。

## 硬性输出规范

1. **引文必须逐字来自检索结果**，保持繁体原样，不改字、不省略、不自行加标点。用户用简体提问时，先按工具返回的繁体原文检索与引用。
2. **出处格式**：优先直接使用 `source`/`verify` 返回的 `citation`（含 CBETA 版本、册、经号、页栏行），例如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA 2026.R3, T08, no. 0235, p. 0749c22)`。
   离线时只有《经名》（CBETA T0235），要说明「未联网校验页码」。
3. **附阅读链接**：`https://deerpark.app/cbeta/{work_id}`（fojin 链接可用 `reader_url`）。
4. **区分来源层级**：`【原文】`是经文；`【AI 导读】`、`explanation`、`summary` 是 deerpark 的 AI 生成内容；`commentaries` 返回的 `note` 是**注文**，不是经文。转述时必须标注「AI 导读/解读」或「某家注疏」，不得混作经文。
5. **检索不到就如实说未找到**，可建议换繁体/换关键词，绝不凭记忆编造引文。`source` 返回 `verified_local: false` 时要提示「未逐字校验」。
6. 同名经有多个译本时（如《心經》T0250/T0251），注明是哪个经号、译者。
7. **`verify` 规则**：
   - `verbatim: true` 且 `bucket: exact` → 可说「fojin 全库逐字命中」；若同时给了 `--cite` 且 `cite_matched: false`，必须说明「引文为真，但不在所给出处」并给出正确出处。fojin 只核对到经号/卷级；给行首（`_p` 行号）时脚本会额外比对命中行号，`line_matched: false` 要说明「经号对、行号不对」。
   - `verbatim: false`（`absent`）→ 明确说「fojin 已收录藏经中未逐字命中」，可给 `closest` 作线索；**不得把它当经文引用**。可提醒「短句在经中多处出现，`cite_matched` 才是出处依据」。
   - 离线/fojin 不可用 → 只能报本地结果，并说明「无法判断整部藏经中是否存在」。
8. **`parallels` 规则**：空结果要说明「该卷暂无可用的跨藏平行对齐」（fojin 只覆盖部分经），不能推断「此经无平行文」；平行文原文保留原语言（bo/pi/sa/zh），不要擅自翻译后当原文。
9. **`commentaries` 规则**：必须声明边界——fojin 经注对齐覆盖不完整，未出现的注家只表示数据里没有；`tier` A/B/C 是对齐质检档次，不是注疏水平；`same_as` 表示同书异版，不能算两家；`total > 显示数` 要写明「共 N 家，呈现 M 家」；`matched: false` 时说「fojin 现有经注数据的经里没有这句」，不要说「历代无人注过」。
10. **`entity` 规则**：知识图谱只作人物/寺院/经典/宗派的线索，不能当经文证据。
11. **`verify --file` 规则**：报告「共 N 句、检查 M 句、命中/近似/未命中各多少」；未命中句不得当作经文引用；提醒「未命中只表示 fojin 已收录藏经中没有，不代表一定不是佛说」。
12. **`cite --line` 规则**：输出 `plain` 或 BibTeX/RIS/CSL 时逐字使用 fojin 返回值，不要自行拼 URL。
13. 结尾可简短标注来源（如「来源：本地经库 + CBETA API + fojin MCP」）。

## 降级规则（脚本已内置，无需手工处理）

- `source`：本地逐字命中 → CBETA `find_source` 补页码；CBETA 不可用 → 本地出处（无页码）；本地未命中 → deerpark 全文检索（标注未校验）。
- `verify`：本地逐字 + fojin 全库；fojin 不可用 → 只报本地并提示无法全库核验。`--file` 模式按句切分（每句 ≥4 汉字），并发 3 路调用 fojin，默认最多 40 句。
- `read`：deerpark Markdown 优先 → 失败读本地 `经文/` 文件 → 仍无则用 fojin `read_passage`。
- `info/title/toc`：deerpark 优先 → 失败用本地 `catalog.tsv` 兜底。
- `dict`：deerpark 五部优先 → 失败回落 fojin 39 部；`--fojin` 直接用 39 部。
- `search --fojin`：本地结果照常返回，fojin 失败只加提示。
- `parallels/commentaries/entity`：依赖 fojin，不可用时明确报错退出（退出码 1）。
- 在线请求均有 7–20 秒超时（fojin 遇 429/5xx 自动重试一次），失败只在 stderr 打 `[warn]`，不阻塞主结果。
- fojin 成功结果写入本地磁盘缓存 `~/.cache/fodian/fojin/`（默认 TTL 30 天）：同一引文/查询第二次直接秒回，**断网时命中缓存仍可返回**。需要最新结果时加全局参数 `--no-cache`（写在子命令前，如 `fodian.py --no-cache verify ...`）或设 `FODIAN_NO_CACHE=1`；可用 `FODIAN_CACHE_DIR`、`FODIAN_CACHE_TTL`（秒）调整。
- 本地库位置可用环境变量 `CBETA_HOME` 覆盖（默认 `~/佛经库`）；fojin MCP 地址可用 `FOJIN_MCP_URL` 覆盖（默认 `https://mcp.fojin.ai/mcp`）。
- 本地逐字检索优先 `rg`，其次 `grep`，都不可用时退回纯 Python 遍历（Windows 可用）。
- 简→繁转换：词组例外表 `scripts/data/s2t_phrases.txt`（1058 条，最长匹配，修正「云何→雲何」「回向→迴向」等）+ 字表 `scripts/data/s2t.txt`（3882 对，按 CBETA 用字校正 众→眾、为→為、伪→偽），离线可用；表缺失时才退回 CBETA `sc2tc`。检索时简繁两种写法都搜并合并去重。

## 参考文件

- `references/deerpark_endpoints.md` / `deerpark_recipes.md`：deerpark 全端点与组合用法
- `references/cbeta_endpoints.md` / `citation_format.md` / `canon_codes.md`：CBETA API 端点、引用格式、藏经代码
- `references/fojin_mcp.md`：fojin MCP 9 个工具、参数、返回字段与覆盖范围
- `references/local_library.md`：本地经库结构、重建与更新方法
- 各子命令 `--help` 可看参数
