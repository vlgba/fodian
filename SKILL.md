---
name: fodian
description: 佛典统一检索（本地大藏经 + CBETA + deerpark）。当用户问佛经原文、某句话出自哪部经、经题/译者/卷数、某部经讲什么、佛学名相解释、佛经故事、名句教授、或需要标准 CBETA 引用格式时使用。默认离线本地逐字检索 5039 部经，联网时自动补充 CBETA 册页栏行页码与 deerpark 导读/辞典；网络不可用自动降级本地。Use for Chinese Buddhist canon / CBETA / Tripitaka / sutra quote source lookup, reading, dictionary, citation.
---

# fodian — 佛典统一检索

一个入口，三层后端，统一输出。**默认先本地精确检索，再联网补页码与导读，失败自动降级。**

| 后端 | 角色 | 何时用 | 数据 |
|---|---|---|---|
| 本地经库 `~/佛经库` | 逐字精确、离线可用 | 所有「找原文 / 找出处 / 搜词」 | CBETA XML P5，5039 部，繁体 |
| CBETA API `cbdata.dila.edu.tw` | 学术引用（册/页/栏/行） | `source` 在线校验、简繁转换 | CBETA 2025.R3 |
| deerpark.app 公开 API | 经题、元数据、AI 导读、辞典、故事、名句、Markdown 经文 | `info/title/toc/read/dict/story/highlight` | 4303 部 + 衍生内容 |

脚本：`scripts/fodian.py`（依赖：Python 3 + `requests`、`aiohttp`；deerpark 用标准库 urllib）。
路径均可用绝对路径 `python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py ...`。

## 决策树：先跑什么

1. **一句话出自哪部经** → `source "<句子>"`（最常用；自动简→繁、本地命中、CBETA 补页码、deerpark 链接）
2. **主题/关键词检索** → `search "<词>" [--canon T] [--limit 8]`
3. **读经文** → `read T0235 [--juan 1] [--max-chars 12000]`（deerpark Markdown，断网读本地）
4. **认识一部经** → `info T0235`（经名/译者/卷数/字数/AI 导读）→ `toc T0235`（品目）
5. **知道经名找经号** → `title "金剛經"`（支持简体、拼音缩写 `jgj`）
6. **解释佛教名相** → `dict "如來藏"`（五部辞典）
7. **找故事 / 名句** → `story "布施"` / `highlight "空"`
8. **只要标准引用** → `cite T0235`
9. **环境是否正常** → `doctor`

所有子命令加 `--json` 输出结构化结果。经号可写 `T0235`、`T08n0235`、`cbeta:T0235`。

## 硬性输出规范

1. **引文必须逐字来自检索结果**，保持繁体原样，不改字、不省略、不自行加标点。用户用简体提问时，先按工具返回的繁体原文检索与引用。
2. **出处格式**：优先直接使用 `source` 返回的 `citation`（含 CBETA 版本、册、经号、页栏行），例如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA 2025.R3, T08, no. 0235, p. 0749c22)`。
   离线时只有《经名》（CBETA T0235），要说明「未联网校验页码」。
3. **附阅读链接**：`https://deerpark.app/cbeta/{work_id}`（多卷可加 `/{juan}`）。
4. **区分来源层级**：`【原文】`是经文；`【AI 导读】`、`explanation`、`summary` 是 deerpark 的 AI 生成内容，转述时必须标注「AI 导读/解读」，不得混作经文。
5. **检索不到就如实说未找到**，可建议换繁体/换关键词，绝不凭记忆编造引文。`source` 返回 `verified_local: false` 时要提示「未逐字校验」。
6. 同名经有多个译本时（如《心經》T0250/T0251），注明是哪个经号、译者。
7. 结尾可简短标注来源（如「来源：本地经库 + CBETA API」）。

## 降级规则（脚本已内置，无需手工处理）

- `source`：本地逐字命中 → CBETA `find_source` 补页码；CBETA 不可用 → 本地出处（无页码）；本地未命中 → deerpark 全文检索（标注未校验）。
- `read`：deerpark Markdown 优先 → 失败读本地 `经文/` 文件。
- `info/title/toc`：deerpark 优先 → 失败用本地 `catalog.tsv` 兜底。
- 在线请求均有 7–8 秒超时，失败只在 stderr 打 `[warn]`，不阻塞主结果。
- 本地库位置可用环境变量 `CBETA_HOME` 覆盖（默认 `~/佛经库`）。
- 简→繁转换用内置本地表 `scripts/data/s2t.txt`（OpenCC STCharacters 首候选，3882 对），离线可用；表缺失时才退回 CBETA `sc2tc`。

## 参考文件

- `references/deerpark_endpoints.md` / `deerpark_recipes.md`：deerpark 全端点与组合用法
- `references/cbeta_endpoints.md` / `citation_format.md` / `canon_codes.md`：CBETA API 端点、引用格式、藏经代码
- `references/local_library.md`：本地经库结构、重建与更新方法
- 各子命令 `--help` 可看参数
