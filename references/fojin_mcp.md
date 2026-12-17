# fojin MCP（mcp.fojin.ai）

佛津（FoJin，https://github.com/xr843/fojin，Apache-2.0）的公开只读 MCP 服务，匿名、免密钥、有限流。
`fodian.py` 通过 JSON-RPC over HTTP（streamable HTTP）直接调用 `tools/call`，不依赖会话。

- 端点：`https://mcp.fojin.ai/mcp`（可用环境变量 `FOJIN_MCP_URL` 覆盖）
- 请求头：`Content-Type: application/json`，`Accept: application/json, text/event-stream`
- 超时：20 秒（`doctor` 10 秒）
- 缓存：成功响应按 `sha1(tool + 参数)` 落盘 `~/.cache/fodian/fojin/<tool>/<xx>/<hash>.json`，默认 TTL 30 天（`FODIAN_CACHE_DIR` / `FODIAN_CACHE_TTL` 可调，`--no-cache` 或 `FODIAN_NO_CACHE=1` 关闭）；失败响应不缓存
- 请求体：
  ```json
  {"jsonrpc":"2.0","id":1,"method":"tools/call",
   "params":{"name":"verify_quote","arguments":{"quote":"應無所住而生其心"}}}
  ```
- 响应：`result.content[0].text` 是一段 JSON 字符串（部分实现可能以 SSE `data:` 行返回）。

## 9 个工具

| 工具 | 必填参数 | 可选 | fodian 子命令 |
|---|---|---|---|
| `verify_quote` | `quote` | `cite`（CBETA 经号如 `T0235`，或 fojin URN 如 `fojin:cbeta/T0235.1`；**不接受行首**，fodian 会自动把 `T08n0235_p0749c22` 归一化为 `T0235`）、`juan` | `verify` |
| `get_parallels` | `text_id`、`juan_num` | — | `parallels`（先 `resolve_urn` 拿 `text_id`） |
| `commentaries` | `quote` | `limit`（默认 8） | `commentaries` |
| `lookup_entity` | `query` | `limit` | `entity` |
| `lookup_dictionary` | `term` | `limit` | `dict --fojin`（及 dict 兜底） |
| `search_corpus` | `query` | `limit`、`lang` | `search --fojin` |
| `resolve_urn` | `urn`（如 `fojin:cbeta/T0251.1`） | — | `parallels` / `read` 内部 |
| `read_passage` | `text_id`、`juan_num` | — | `read` 的最后一级兜底 |
| `cite` | `urn` 或 `ref` 或 `quote` | — | `cite --line/--urn`（plain / bibtex / ris / csl） |

## 关键返回字段

**verify_quote**
- `verbatim`（bool）、`bucket`（`exact` / `near` / `absent`）、`similarity`
- `matches[]`：`title_zh`、`cbeta_id`、`juan_num`、`urn`、`line_ref`、`cbeta_line_head`、`line_urn`、`citation`、`reader_url`、`canon_class`、`license`、`attribution`
- `cite_resolved` / `cite_matched` / `juan_matched`（给了 `cite` 时）
- `closest`（未命中时最接近的窗口与字符 diff）、`caveats`
- 实测：「應無所住而生其心」→ exact，T0235，`T08n0235_p0749c22`，`《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`
- 实测：「前世五百次回眸才換來今生擦肩而過」→ absent，similarity 0.1875，closest 为《天目中峰廣錄》
- 注意：短句在经中多处出现，`verbatim` 只证明存在，出处判断看 `cite_matched`
- 注意：`cite_matched` 只核对到经号/卷级，不核对具体行号；`fodian.py verify` 对 `_p` 行首会额外用 `matches[].line_ref` 做行级比对（结果字段 `cite_line` / `line_matched`）

**get_parallels**
- `source`：`total_chunks`、`chunks_with_parallels`
- `parallels[]`：`lang`（bo/pi/sa/zh…）、`title`、`text`、`confidence`、`source`（如 `mitra-parallel`）、`urn`、`reader_ref`
- 实测：T0251（心经，text_id 9）50 条藏文平行；T0235（金刚经）0 条对齐
- 覆盖范围有限：心经、维摩诘、法华↔Toh 113/259、小品般若↔Toh 11、阿含↔尼柯耶、法句经等

**commentaries**
- `matched`、`base_work`、`base_title`、`base_urn`、`base_reader_url`、`passage`、`line_from`、`line_to`
- `total`、`truncated`、`commentaries[]`：`work`、`title`、`tier`（A/B/C 对齐质检档次）、`note`（截断的注文）、`anchor`、`base_line`、`same_as`（同书异版）、`urn`、`reader_url`
- `available_sutras[]`（未命中时）：`base_work`、`base_title`、`commentary_count`、`line_coverage_pct`
- `caveats[]`
- 实测：金刚经 52 家注；俱舍论 5 家；「色不異空 空不異色」未命中

**lookup_dictionary**：`entries[]` → `headword`、`definition`、`lang`、`source_name`（如 丁福保佛学大辞典、Soothill 中英佛学辞典）
**lookup_entity**：`entities[]` → `entity_type`、`name_zh`、`name_sa`、`name_pi`、`name_bo`、`name_en`、`description`、`relation_count`、`text_id`、`properties.cbeta_id`
**search_corpus**：`results[]` → `urn`、`text_id`、`juan_num`、`title_zh`、`cbeta_id`、`snippet`、`score`
**resolve_urn**：`exists`、`text_id`、`juan`、`reader_url_absolute`
**read_passage**：`urn`、`text_id`、`cbeta_id`、`title_zh`、`juan_num`、`lang`、`content`、`char_count`
**cite**：`urn`、`reader_url`、`cbeta_id`、`title`、`juan`、`line_ref`、`cbeta_line_head`、`plain`、`bibtex`、`ris`、`csl_json`、`license`
- 实测 `cite --line T08n0235_p0749c22` → `plain: 《金剛般若波羅蜜經》(CBETA, T08, no. 235, p. 749c22)`，含 BibTeX/RIS/CSL-JSON
- `verify --file` 会并发 3 路逐句调用 `verify_quote`（每句需 ≥4 个汉字）

## 边界与隐私

- 只读，不需要也不接受任何密钥。
- 查询内容（引文、关键词）会发送到 `fojin.ai` / `mcp.fojin.ai`，敏感材料不要发送。
- 经注数据只覆盖部分经（目前《金剛般若波羅蜜經》《阿毘達磨俱舍論》），且一部注疏约有一半未被对齐。
- 核验语料以汉文（CBETA）为主，不检索巴利/藏/梵平行文；生僻字异体尚未折叠。
- 服务不可达时：`verify` 降级为本地检索；`parallels` / `commentaries` / `entity` 直接报错退出。
