# fodian — Unified Buddhist Canon Search Skill

[繁體中文](README.md) | **English**

> One entry point, four main backends + three textual-criticism helpers, one unified output. Local exact search comes first; when online it adds page references, verification and reading guides, and switches automatically on failure.

`fodian` is an Agent Skill for the Chinese Buddhist canon (extending to Pali/Tibetan parallels). It works in any environment that supports `SKILL.md` (WorkBuddy, Claude Code, etc.). It turns questions such as "which sutra contains this sentence", "what do classical commentaries say", or "what is the Tibetan parallel of the Heart Sutra" into a single CLI with 18 subcommands (including `revision` for CBETA editorial corrections, `catalog` for DILA authority catalogues, and `sanskrit` for GRETIL Sanskrit editions), and outputs citations in standard CBETA format.

> The **companion methodology's motto** is "深入經藏智慧如海" (enter the canon deeply; wisdom is vast as the sea), with the vision "中華文化全景呈現" (present the full panorama of Chinese culture). `fodian` covers the evidence layer — find the text, verify the source, make the citation. See the [Research Prompt Handbook](#research-prompt-handbook-methodology-companion) below.

## Four Backends

| Backend | Role | When used | Scale |
|---|---|---|---|
| Local library `~/佛经库` | Exact full-text search, works offline | `source` / `search` / offline `read` | CBETA XML P5, 5,039 texts, Traditional Chinese |
| CBETA API `cbdata.dila.edu.tw` | Scholarly citation (volume/page/column/line) | `source` online page verification | CBETA 2026.R3 |
| deerpark.app public API | Titles, metadata, AI guides, dictionaries, stories, highlights, Markdown texts | `info/title/toc/read/dict/story/highlight` | 4,303 full texts; 4,267 works with AI guides (19,306 guides) |
| fojin MCP `mcp.fojin.ai` | Whole-corpus quote verification, cross-canon parallels, sutra-commentary alignment, knowledge graph, 39 dictionaries, semantic search | `verify/parallels/commentaries/entity/cite --line/search --fojin/dict --fojin` | 11,600+ texts, 660+ sources, no API key |

## Key Features

- **Offline first**: when the network is unavailable it switches to the local library automatically; `source` / `search` / `read` / `verify` (local part) keep working.
- **Verbatim fidelity**: quotations always come from search results, kept in Traditional Chinese as-is — no character changes, omissions, or added punctuation.
- **Quote verification**: `verify` checks both the 5,039 local texts and the whole fojin corpus, distinguishing "real quote, wrong source", "wrong line number" and "not found in the canon"; `--file` verifies an entire article sentence by sentence.
- **Cross-canon parallels**: `parallels` finds Chinese ↔ Pali ↔ Tibetan alignments (Heart Sutra, Vimalakirti, Lotus Sutra, Aṣṭasāhasrikā, Āgama ↔ Nikāya, Dhammapada, etc.).
- **Sutra–commentary reading**: `commentaries` returns classical commentaries on a given sentence and explicitly states coverage limits.
- **Standard citations**: `cite --line` outputs CBETA line IDs, URNs, and BibTeX / RIS / CSL-JSON.
- **Simplified, Traditional & variant forms**: offline conversion via a 1,058-entry phrase exception table, a 3,882-pair character table (calibrated to CBETA usage), and a variant-character table (20 chars / 8 groups, e.g. 恆≡恒, 缽≡鉢, 於≡于); searches expand and de-duplicate all equivalent forms, matching deerpark's 2026-12 behavior.
- **Multi-backend switching**: `read` deerpark → local → fojin; `dict` deerpark → fojin; online requests time out after 7–20 s and retry once on 429/5xx.
- **Result caching**: successful fojin responses are cached in `~/.cache/fodian/fojin/` (30-day TTL); repeat checks return instantly and still work offline from cache; `--no-cache` or `FODIAN_NO_CACHE=1` forces refresh.

## Installation

```bash
git clone https://github.com/vlgba/fodian.git
bash fodian/install.sh                      # auto-detected target: ~/.workbuddy/skills/fodian
# or specify a directory: bash fodian/install.sh ~/.claude/skills/fodian
```

The install target is resolved dynamically: `~/.workbuddy/skills/fodian` is preferred (current WorkBuddy path); the legacy `~/.workbuddy-ai/skills/fodian` is used only when that `skills` directory does not exist. Run `bash fodian/install.sh --print-target` to see the resolved path, or set `FODIAN_HOME=/your/path` to override.

Dependencies: Python 3.8+, `pip install requests aiohttp` (only needed by the CBETA backend; deerpark/fojin use the standard library `urllib`).
Local full-text search prefers `rg`, falls back to `grep`, then to a pure-Python scan (works on Windows).

### Agent prompt (one-liner install)

Any agent that can clone a repository can install this skill from a single prompt:

```
請幫我安裝 skill：https://github.com/vlgba/fodian
```

The agent should: clone the repo → run `bash fodian/install.sh` (or pass a target directory) → `pip install -r requirements.txt` if needed → run `python3 scripts/fodian.py doctor` to verify. The local library below is optional; without it the online backends still work.

### Local library (optional, strongly recommended)

Default path `~/佛经库`, overridable with the `CBETA_HOME` environment variable. See [`references/local_library.md`](references/local_library.md):

```
~/佛经库/
├── cbeta-xml/             CBETA official XML P5 (~2.0 GB)
├── 经文/                   5,039 clean Traditional Chinese texts (~774 MB)
├── catalog.tsv            Full catalog (category / ID / title / translator / juan / path / char count)
└── 工具/cbeta_gaiji/       Rare-character mapping table
```

### Self-check

```bash
# Resolve the install directory dynamically (override with FODIAN_HOME; new path first)
D="$(for d in "${FODIAN_HOME:-}" "$HOME/.workbuddy/skills/fodian" "$HOME/.workbuddy-ai/skills/fodian"; do [ -n "$d" ] && [ -f "$d/scripts/fodian.py" ] && { printf '%s' "$d"; break; }; done)"
python3 "$D/scripts/fodian.py" --version
python3 "$D/scripts/fodian.py" doctor
python3 "$D/scripts/selftest.py"            # 51 regression tests (online, deerpark guides + cache + criticism helpers)
python3 "$D/scripts/selftest.py" --offline  # offline/local only (27 tests)
```

## Quick Start

```bash
# D is the directory resolved in the previous section; run that D="..." line first if skipped
F="python3 $D/scripts/fodian.py"

# 1. Which sutra contains this sentence (local exact → CBETA page ref → deerpark link)
$F source "應無所住而生其心"

# 2. Verify quote authenticity and source (fojin whole corpus + local); check a given citation/line
$F verify "應無所住而生其心"
$F verify "應無所住而生其心" --cite T08n0235_p0749c22
$F verify --file article.txt            # sentence-by-sentence over a whole article

# 3. Full-text search (--fojin adds whole-corpus semantic search)
$F search "眾生皆有佛性" --canon T --limit 8
$F search "如來藏" --fojin

# 4. Cross-canon parallels / classical commentaries / knowledge graph
$F parallels T0251 --limit 5
$F commentaries "應無所住而生其心" --limit 10
$F entity "龍樹"

# 5. Read and get to know a text
$F read T0235 --juan 1
$F info T0251
$F toc T0262
$F title "心經"

# 6. Dictionaries / stories / highlights
$F dict "如來藏"            # deerpark, 5 dictionaries
$F dict "般若" --fojin      # fojin, 39 dictionaries
$F story "布施"
$F highlight "空"

# 7. Standard citations (work ID / line-level BibTeX / RIS / CSL)
$F cite T0235
$F cite --line T08n0235_p0749c22
$F cite --line T08n0235_p0749c22 --format bibtex
```

Every subcommand supports `--json`. Work IDs may be written `T0235`, `T08n0235`, or `cbeta:T0235`; run `--help` on any subcommand for full options.

## Subcommands

| Subcommand | Purpose | Backends |
|---|---|---|
| `source` | Find the source of a sentence / quote | local + CBETA + deerpark |
| `verify` | Verify quote authenticity and whether work/juan/line match; `--file` batch mode | local + fojin |
| `search` | Local full-text search; `--fojin` adds semantic search | local (+ fojin) |
| `parallels` | Cross-canon parallels for a work/juan (Chinese ↔ Pali ↔ Tibetan) | fojin |
| `commentaries` | Classical commentaries on a sentence | fojin |
| `entity` | Knowledge graph: people / temples / texts / schools | fojin |
| `read` | Read a sutra (deerpark → local → fojin) | multi-backend |
| `info` | Metadata, AI guide and per-juan guides for a work (`--juan`/`--limit`) | deerpark → local |
| `title` | Find work IDs by title / alias / translator | deerpark → local |
| `toc` | Table of contents (chapters / juan) | deerpark |
| `dict` | Term dictionary (5 deerpark; 39 with `--fojin`) | deerpark → fojin |
| `story` | Buddhist stories | deerpark |
| `highlight` | Essential teachings / famous lines | deerpark |
| `cite` | Standard citations; `--line/--urn` for line IDs / URN / BibTeX / RIS / CSL | local + fojin |
| `revision` | CBETA editorial revision records (line ID / ID / revision text) | revisiondb.cbeta.org |
| `catalog` | DILA authority catalogue (translator, date, parallel editions, Sanskrit/Tibetan titles); `--catalogs` searches local catalogues | authority.dila.edu.tw + local |
| `sanskrit` | GRETIL Sanskrit editions (IAST; `--edition`, `--grep`, `--url`) | gretil.sub.uni-goettingen.de |
| `doctor` | Environment self-check (8 checks) | all |

## Output Rules (enforced on the Agent via SKILL.md)

1. Quotations must come verbatim from search results, kept in Traditional Chinese — no edits, omissions, or added punctuation.
2. Prefer the `citation` returned by `source`/`verify`, e.g. `《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`.
3. `verify`: when `verbatim: false`, state explicitly that the quote was not matched verbatim in fojin's corpus and do not quote it as scripture; when `cite_matched: false`, correct the source; line IDs with `_p` also trigger a line-level comparison.
4. `commentaries`: state that coverage is incomplete, that `tier` is a QA grade rather than commentary quality, that `same_as` marks variant editions of the same book, and that commentary text is not scripture.
5. `parallels`: an empty result only means "no alignment for this juan" — do not infer "this text has no parallels"; preserve the original language.
6. If nothing is found, say so honestly and never fabricate quotes from memory; distinguish scripture from deerpark AI guides.

## Fallback Rules

- `source`: local exact → CBETA `find_source` for page refs; CBETA unavailable → local citation (no page ref); local miss → deerpark full-text search (marked unverified).
- `verify`: local + fojin; fojin unavailable → report local only and note that whole-corpus verification was not possible.
- `read`: deerpark → local `经文/` → fojin `read_passage`.
- `info/title/toc`: deerpark → local `catalog.tsv`.
- `dict`: deerpark (5) → fojin (39).
- `parallels/commentaries/entity`: require fojin; exit with a clear error (code 1) when unavailable.
- Cache: successful fojin responses go to `~/.cache/fodian/fojin/`; `FODIAN_CACHE_DIR` changes the directory, `FODIAN_CACHE_TTL` the TTL (seconds), `FODIAN_NO_CACHE=1` or global `--no-cache` disables it.
- Environment variables: `CBETA_HOME` (local library path), `FOJIN_MCP_URL` (fojin MCP endpoint).

## Repository Layout

```
fodian/
├── SKILL.md                      Skill entry: backend table, decision tree, output rules, fallback rules
├── README.md                     Traditional Chinese README
├── README.en.md                  English README
├── LICENSE                       MIT
├── install.sh                    Installer
├── requirements.txt              Python dependencies (requests, aiohttp)
├── CHANGELOG.md                  Version history
├── handbook/                     Methodology and research outputs (not installed by install.sh)
│   ├── 佛典深度研究提示詞參考_v4.5.md
│   └── 研究成果/                  18 research reports + index (self-contained HTML)
│       └── index.html            Index entry, reports linked via relative URLs
├── .github/workflows/selftest.yml  Scheduled regression (offline on push, online every Monday)
├── references/
│   ├── canon_codes.md            Official CBETA canon code table (41 codes, sigla, print sources)
│   ├── cbeta_endpoints.md        CBETA API endpoints
│   ├── citation_format.md        Citation formats
│   ├── deerpark_endpoints.md     deerpark endpoints
│   ├── deerpark_recipes.md       deerpark recipes
│   ├── fojin_mcp.md              fojin MCP tools, fields, coverage limits
│   └── local_library.md          Local library layout, rebuild and update
└── scripts/
    ├── fodian.py                 Unified CLI (18 subcommands)
    ├── cbeta_api.py              CBETA API wrapper (cache, retry, rate limit)
    ├── selftest.py               Regression tests (51; --offline runs 27)
    ├── build_library.py          Build the local library from CBETA XML
    └── data/
        ├── s2t.txt               Simplified→Traditional character table
        ├── s2t_phrases.txt       Simplified→Traditional phrase exceptions (1,058 entries)
        └── variants.txt          Variant-character equivalence groups (20 chars / 8 groups)
```

## Research Prompt Handbook (methodology companion)

`fodian` supplies the **evidence** — find the text, verify the source, make the citation. The companion handbook supplies the **method and discipline** — which prompt to use, how to separate textual layers, and how to self-check before delivery. The two are designed to work together but install independently.

> **v4.5 (three volumes merged, with geographic gazetteer) | 2026-12-18.** Motto: "深入經藏智慧如海" (enter the canon deeply; wisdom is vast as the sea). Vision: "中華文化全景呈現". Citation examples use `CBETA 2026.R3`.
>
> Full text: [repository `handbook/`](handbook/佛典深度研究提示詞參考_v4.5.md) | [open on GitHub](https://github.com/vlgba/fodian/blob/main/handbook/佛典深度研究提示詞參考_v4.5.md). The handbook is repository-only and **not installed** by `install.sh`.

**Structure.** Part I (§§1–11) is the ready-to-copy reference: engine rules, prompt library, failure lookup, variable table, delivery spec, workflows, follow-up phrases, delivery gates, and a `fodian` command cheat sheet. Part II (§§12–20) explains the reasoning and correct usage. §21 is a geographic gazetteer appendix (not counted among the prompts).

**Six stages** are the quick index for choosing a prompt: 識藏 (identify) → 通文 (read verbatim) → 達義 (interpret) → 證成 (verify) → 成器 (build) → 如海 (present/share). The first four are "entering the canon"; the last two are "wisdom as the sea". The **27 prompts** fall into nine groups: A bibliography, B text interpretation, C thought systems, D textual criticism and parallel reading, E teaching, F research/data, G site operations, H presentation, I geographic gazetteer.

**Quick start formula**: `〔task with variables filled〕＋〔output structure〕＋〔engine rules〕＋〔delivery gates〕`. Pick a stage and prompt; replace `{{ }}` (use `fodian title "書名"` if unsure of the work ID); paste the full engine rules for formal work, the short form for daily Q&A; draft the outline and source list before filling in content; finally run the **16 delivery gates** (§9).

**Verification wording** is prescribed (complementing the output rules above): a verified quote in the stated source is "matched verbatim in the specified text" — never "therefore certainly authored by X"; a verbatim match elsewhere is "quote attested, stated source incorrect" — never "a fake quote"; no verbatim match is "not matched in the corpus searched this time, pending review" — never "never existed"; semantic matches are "leads for further tracing", not "original text confirmed"; offline results are "local verification only", never "whole-canon verification".

**Minimal reliable loop**: define the object → retrieve the text → separate layers → check evidence → build the argument → state boundaries → publish. It scales from a single famous quote to a whole canon site without changing the evidence standard.

### Research Outputs (worked examples of the methodology)

The handbook supplies the method; [研究成果/](handbook/研究成果/index.html) supplies 18 worked examples. Each report includes a dedicated doctrinal-analysis chapter, reads the core teachings and their place in intellectual history from a Buddhist-studies perspective, and verifies quotations verbatim against the local CBETA library and official sources.

| Group | Topic | Count | Scope |
|---:|---|---:|---|
| 01 | Buddhist canons | 7 | Taishō, continued Taishō, Supplement, extra-canonical texts, South Asian translation, national-library rare books, later canon supplements |
| 02 | New editions and source studies | 4 | Historiography of Buddhist sources, historical-dynasty collections, Northern Wei stone inscriptions, monastery gazetteers |
| 03 | Modern Buddhist scholarship | 6 | Taixu (with draft comparison), Yinshun, Lü Cheng, Yanpei and Diguan (same author, different editions) |
| 04 | CBETA selections | 1 | Experimental selections: supplementary, collated, re-translated and compiled texts |

Reports live in the repository only and are **not installed** by `install.sh`. They are self-contained HTML files linked by relative URLs and open offline. A few external URLs in the body are reference links, not runtime dependencies; copyright and usage of quoted CBETA texts follow [CBETA's official terms](https://www.cbeta.org/).

## Related Skills & MCP

fodian focuses on "find the text, verify the source, make the citation" and complements the following skills (each installed independently):

| Skill | Focus | Install |
|---|---|---|
| `dharmamitra` | Tibetan/Sanskrit/Chinese/Pali translation, parallel search, collation, OCR (DharmaMitra / DharmaNexus public APIs) | `git clone https://github.com/dharmamitra/dharmamitra-skills`, copy `skills/dharmamitra` into your skills directory |
| `buddhism` | Nyingma Madhyamaka/emptiness knowledge map and correctness anchors (with the `buddhist-texts` search service) | `git clone https://github.com/BuddhismAI/buddhist-agent-skills`, copy `skills/buddhism` into your skills directory |

If your client supports MCP, register fojin and buddhist-texts as native MCP servers (`~/.workbuddy-ai/mcp.json`):

```json
{
  "mcpServers": {
    "fojin": { "type": "streamableHttp", "url": "https://mcp.fojin.ai/mcp" },
    "buddhist-texts": { "type": "streamableHttp", "url": "https://api.shuiyue.ai/mcp" }
  }
}
```

After saving, click "Trust" for the new servers on the connector management page.

## Data Sources & Credits

- **CBETA (Chinese Buddhist Electronic Text Association)** (<https://cbeta.org>): canon source texts and API; texts licensed CC BY-NC-SA 3.0 TW.
- **deerpark.app** (<https://deerpark.app>): public API, AI guides, dictionaries, and reading links.
- **FoJin 佛津** (<https://github.com/xr843/fojin>, Apache-2.0): public MCP service (quote verification, parallels, commentary alignment, knowledge graph, dictionaries).
- **OpenCC** (Apache-2.0): source of the Simplified/Traditional tables.
- **shiwuxiu/cbeta-skill** (MIT): origin of `scripts/cbeta_api.py`.

This repository contains only search tools and documentation, no scripture text. Queries are sent on demand to the public CBETA / deerpark / fojin endpoints; do not use online features with sensitive material.
