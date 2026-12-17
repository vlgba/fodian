# fodian — 佛典统一检索 Skill

> 一个入口，四层后端，统一输出。默认先本地精确检索，再联网补页码、核验与导读，失败自动降级。

`fodian` 是面向汉文大藏经（并延伸至巴利/藏文平行文）的 Agent Skill，适用于 WorkBuddy / Claude Code 等支持 `SKILL.md` 的环境。把「这句话出自哪部经」「是不是伪经」「历代注疏怎么讲」「心经的藏文平行文是什么」等需求收敛成一组统一 CLI 子命令，输出可直接引用的 CBETA 标准格式。

## 四层后端

| 后端 | 角色 | 何时使用 | 数据规模 |
|---|---|---|---|
| 本地经库 `~/佛经库` | 逐字精确、离线可用 | `source` / `search` / 离线 `read` | CBETA XML P5，5039 部，繁体 |
| CBETA API `cbdata.dila.edu.tw` | 学术引用（册/页/栏/行） | `source` 在线校验页码 | CBETA 2026.R3 |
| deerpark.app 公开 API | 经题、元数据、AI 导读、辞典、故事、名句、Markdown 经文 | `info/title/toc/read/dict/story/highlight` | 4303 部 + 衍生内容 |
| fojin MCP `mcp.fojin.ai` | 全库引文核验、跨藏平行文、经注对读、知识图谱、39 部辞典、语义检索 | `verify/parallels/commentaries/entity/cite --line/search --fojin/dict --fojin` | 11,600+ 文本，660+ 源，免密钥 |

## 核心特性

- **离线优先**：断网自动降级到本地经库；`source` / `search` / `read` / `verify`（本地部分）仍可用。
- **逐字校验**：引文一律来自检索结果，保持繁体原样，不改字、不省略、不自动加标点。
- **引文核验**：`verify` 同时查本地 5039 部与 fojin 全库，能区分「引文为真但出处错」「行号不对」「藏经中不存在」；支持 `--file` 整篇逐句核验。
- **跨藏平行文**：`parallels` 查汉↔巴↔藏对齐（心经、维摩诘、法华、小品般若、阿含↔尼柯耶、法句经等）。
- **经注对读**：`commentaries` 返回历代注家对某句经文的注疏，并强制声明覆盖边界。
- **标准引用**：`cite --line` 直接产出 CBETA 行首、URN、BibTeX / RIS / CSL-JSON。
- **简繁通吃**：词组例外表（1058 条）+ 字表（3882 对，按 CBETA 用字校正）离线转换，检索时简繁两种写法合并去重。
- **多后端降级**：`read` deerpark → 本地 → fojin；`dict` deerpark → fojin；在线请求 7–20 秒超时、429/5xx 自动重试一次。
- **结果缓存**：fojin 成功结果落盘 `~/.cache/fodian/fojin/`（TTL 30 天），重复核验秒回，断网命中缓存仍可用；`--no-cache` 或 `FODIAN_NO_CACHE=1` 可强制刷新。

## 安装

```bash
git clone https://github.com/vlgba/fodian.git
bash fodian/install.sh                      # 默认装到 ~/.workbuddy-ai/skills/fodian
# 或指定目录：bash fodian/install.sh ~/.claude/skills/fodian
```

依赖：Python 3.8+，`pip install requests aiohttp`（仅 CBETA 后端需要；deerpark/fojin 用标准库 urllib）。
本地逐字检索优先用 `rg`，没有则用 `grep`，都没有则退回纯 Python 遍历（Windows 可用）。

### 本地经库（可选，但强烈建议）

默认路径 `~/佛经库`，可用环境变量 `CBETA_HOME` 覆盖。结构见 [`references/local_library.md`](references/local_library.md)：

```
~/佛经库/
├── cbeta-xml/             CBETA 官方 XML P5（约 2.0G）
├── 经文/                   5039 部干净繁体文本（约 774M）
├── catalog.tsv            全库总目录（部类/经号/经名/译者/卷数/路径/字数）
└── 工具/cbeta_gaiji/       生僻字对照表
```

### 自检

```bash
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py --version
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py doctor
python3 ~/.workbuddy-ai/skills/fodian/scripts/selftest.py            # 28 项回归测试（含在线与缓存）
python3 ~/.workbuddy-ai/skills/fodian/scripts/selftest.py --offline  # 仅离线/本地（15 项）
```

## 快速开始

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

所有子命令均支持 `--json`；经号可写 `T0235`、`T08n0235`、`cbeta:T0235`；各子命令 `--help` 查看完整参数。

## 子命令一览

| 子命令 | 用途 | 依赖 |
|---|---|---|
| `source` | 查一句话/一句经文的出处 | 本地 + CBETA + deerpark |
| `verify` | 核验引文真伪、经号/卷/行号是否对得上；`--file` 批量 | 本地 + fojin |
| `search` | 本地全文检索；`--fojin` 加全库语义检索 | 本地（+ fojin） |
| `parallels` | 某经某卷的跨藏平行文（汉↔巴↔藏） | fojin |
| `commentaries` | 历代注家对某句经文的注疏 | fojin |
| `entity` | 知识图谱：人物/寺院/经典/宗派 | fojin |
| `read` | 读经文（deerpark → 本地 → fojin） | 多后端 |
| `info` | 一部经的元数据与 AI 导读 | deerpark → 本地 |
| `title` | 按经题/别名/译者搜经号 | deerpark → 本地 |
| `toc` | 目录（品/卷） | deerpark |
| `dict` | 名相辞典（五部；`--fojin` 39 部） | deerpark → fojin |
| `story` | 佛经故事 | deerpark |
| `highlight` | 精华教授/名句 | deerpark |
| `cite` | 标准引用；`--line/--urn` 给出行首/URN/BibTeX/RIS/CSL | 本地 + fojin |
| `doctor` | 环境自检（7 项） | 全部 |

## 输出规范（SKILL.md 中约束 Agent）

1. 引文逐字来自检索结果，保持繁体原样，不改字、不省略、不自行加标点。
2. 出处优先使用 `source`/`verify` 返回的 `citation`，如
   `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`。
3. `verify`：`verbatim: false` 必须明说「fojin 已收录藏经中未逐字命中」，不得当作经文引用；`cite_matched: false` 要纠正出处；行首 `_p` 行号会额外做行级比对。
4. `commentaries`：必须声明覆盖不完整、`tier` 是质检档次不是注疏水平、`same_as` 是同一部书的异版、注文不是经文。
5. `parallels`：空结果只说「该卷暂无对齐」，不能推断「此经无平行文」；保留原语言。
6. 检索不到就如实说未找到，绝不凭记忆编造引文；区分经文原文与 deerpark 的 AI 导读。

## 降级规则

- `source`：本地逐字 → CBETA `find_source` 补页码；CBETA 不可用 → 本地出处（无页码）；本地未命中 → deerpark 全文检索（标注未校验）。
- `verify`：本地 + fojin；fojin 不可用 → 只报本地并提示无法全库核验。
- `read`：deerpark → 本地 `经文/` → fojin `read_passage`。
- `info/title/toc`：deerpark → 本地 `catalog.tsv`。
- `dict`：deerpark 五部 → fojin 39 部。
- `parallels/commentaries/entity`：依赖 fojin，不可用时明确报错退出（退出码 1）。
- 缓存：fojin 成功响应写入 `~/.cache/fodian/fojin/`；`FODIAN_CACHE_DIR` 改目录、`FODIAN_CACHE_TTL` 改 TTL（秒）、`FODIAN_NO_CACHE=1` 或全局 `--no-cache` 关闭。
- 环境变量：`CBETA_HOME`（本地经库路径）、`FOJIN_MCP_URL`（fojin MCP 地址）。

## 目录结构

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

## 配套技能与 MCP

fodian 专注「查原文、核出处、做引用」，可与下列技能互补使用（各自独立安装，互不依赖）：

| 技能 | 定位 | 安装 |
|---|---|---|
| `dharmamitra` | 藏/梵/汉/巴经典翻译、平行文检索、校勘与 OCR（DharmaMitra / DharmaNexus 公开 API） | `git clone https://github.com/dharmamitra/dharmamitra-skills`，复制 `skills/dharmamitra` 到技能目录 |
| `buddhism` | 宁玛派中观/空性等主题知识地图与正确性锚点（配 `buddhist-texts` 检索服务） | `git clone https://github.com/BuddhismAI/buddhist-agent-skills`，复制 `skills/buddhism` 到技能目录 |

如客户端支持 MCP，可把 fojin 与 buddhist-texts 注册为原生 MCP（`~/.workbuddy-ai/mcp.json`）：

```json
{
  "mcpServers": {
    "fojin": { "type": "streamableHttp", "url": "https://mcp.fojin.ai/mcp" },
    "buddhist-texts": { "type": "streamableHttp", "url": "https://api.shuiyue.ai/mcp" }
  }
}
```

保存后需在连接器管理页对新增服务器点「信任」才会生效。

## 数据来源与致谢

- **CBETA 中华电子佛典协会**（<https://cbeta.org>）：大藏经底本与 API，经文 CC BY-NC-SA 3.0 TW。
- **deerpark.app**（<https://deerpark.app>）：公开 API、AI 导读、辞典与阅读链接。
- **FoJin 佛津**（<https://github.com/xr843/fojin>，Apache-2.0）：公开 MCP 服务（引文核验、平行文、经注对读、知识图谱、辞典）。
- **OpenCC**（Apache-2.0）：简繁对照表来源。
- **shiwuxiu/cbeta-skill**（MIT）：`scripts/cbeta_api.py` 来源。

本仓库只包含检索工具与文档，不包含任何经文原文；查询会按需发往 CBETA / deerpark / fojin 的公开接口，敏感材料请勿使用在线功能。
