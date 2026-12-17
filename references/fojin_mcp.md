# fojin MCP（mcp.fojin.ai）

佛津（FoJin，https://github.com/xr843/fojin，Apache-2.0）的公開只讀 MCP 服務，匿名、免密鑰、有限流。
`fodian.py` 通過 JSON-RPC over HTTP（streamable HTTP）直接調用 `tools/call`，不依賴會話。

- 端點：`https://mcp.fojin.ai/mcp`（可用環境變量 `FOJIN_MCP_URL` 覆蓋）
- 請求頭：`Content-Type: application/json`，`Accept: application/json, text/event-stream`
- 超時：20 秒（`doctor` 10 秒）
- 緩存：成功響應按 `sha1(tool + 參數)` 落盤 `~/.cache/fodian/fojin/<tool>/<xx>/<hash>.json`，默認 TTL 30 天（`FODIAN_CACHE_DIR` / `FODIAN_CACHE_TTL` 可調，`--no-cache` 或 `FODIAN_NO_CACHE=1` 關閉）；失敗響應不緩存
- 請求體：
  ```json
  {"jsonrpc":"2.0","id":1,"method":"tools/call",
   "params":{"name":"verify_quote","arguments":{"quote":"應無所住而生其心"}}}
  ```
- 響應：`result.content[0].text` 是一段 JSON 字符串（部分實現可能以 SSE `data:` 行返回）。

## 9 個工具

| 工具 | 必填參數 | 可選 | fodian 子命令 |
|---|---|---|---|
| `verify_quote` | `quote` | `cite`（CBETA 經號如 `T0235`，或 fojin URN 如 `fojin:cbeta/T0235.1`；**不接受行首**，fodian 會自動把 `T08n0235_p0749c22` 歸一化為 `T0235`）、`juan` | `verify` |
| `get_parallels` | `text_id`、`juan_num` | — | `parallels`（先 `resolve_urn` 拿 `text_id`） |
| `commentaries` | `quote` | `limit`（默認 8） | `commentaries` |
| `lookup_entity` | `query` | `limit` | `entity` |
| `lookup_dictionary` | `term` | `limit` | `dict --fojin`（及 dict 兜底） |
| `search_corpus` | `query` | `limit`、`lang` | `search --fojin` |
| `resolve_urn` | `urn`（如 `fojin:cbeta/T0251.1`） | — | `parallels` / `read` 內部 |
| `read_passage` | `text_id`、`juan_num` | — | `read` 的最後一級兜底 |
| `cite` | `urn` 或 `ref` 或 `quote` | — | `cite --line/--urn`（plain / bibtex / ris / csl） |

## 關鍵返回字段

**verify_quote**
- `verbatim`（bool）、`bucket`（`exact` / `near` / `absent`）、`similarity`
- `matches[]`：`title_zh`、`cbeta_id`、`juan_num`、`urn`、`line_ref`、`cbeta_line_head`、`line_urn`、`citation`、`reader_url`、`canon_class`、`license`、`attribution`
- `cite_resolved` / `cite_matched` / `juan_matched`（給了 `cite` 時）
- `closest`（未命中時最接近的窗口與字符 diff）、`caveats`
- 實測：「應無所住而生其心」→ exact，T0235，`T08n0235_p0749c22`，`《金剛般若波羅蜜經》：「應無所住而生其心」(CBETA, T08, no. 235, p. 749c22)`
- 實測：「前世五百次回眸才換來今生擦肩而過」→ absent，similarity 0.1875，closest 為《天目中峯廣錄》
- 注意：短句在經中多處出現，`verbatim` 只證明存在，出處判斷看 `cite_matched`
- 注意：`cite_matched` 只核對到經號/卷級，不核對具體行號；`fodian.py verify` 對 `_p` 行首會額外用 `matches[].line_ref` 做行級比對（結果字段 `cite_line` / `line_matched`）

**get_parallels**
- `source`：`total_chunks`、`chunks_with_parallels`
- `parallels[]`：`lang`（bo/pi/sa/zh…）、`title`、`text`、`confidence`、`source`（如 `mitra-parallel`）、`urn`、`reader_ref`
- 實測：T0251（心經，text_id 9）50 條藏文平行；T0235（金剛經）0 條對齊
- 覆蓋範圍有限：心經、維摩詰、法華↔Toh 113/259、小品般若↔Toh 11、阿含↔尼柯耶、法句經等

**commentaries**
- `matched`、`base_work`、`base_title`、`base_urn`、`base_reader_url`、`passage`、`line_from`、`line_to`
- `total`、`truncated`、`commentaries[]`：`work`、`title`、`tier`（A/B/C 對齊質檢檔次）、`note`（截斷的注文）、`anchor`、`base_line`、`same_as`（同書異版）、`urn`、`reader_url`
- `available_sutras[]`（未命中時）：`base_work`、`base_title`、`commentary_count`、`line_coverage_pct`
- `caveats[]`
- 實測：金剛經 52 家注；俱舍論 5 家；「色不異空 空不異色」未命中

**lookup_dictionary**：`entries[]` → `headword`、`definition`、`lang`、`source_name`（如 丁福保佛學大辭典、Soothill 中英佛學辭典）
**lookup_entity**：`entities[]` → `entity_type`、`name_zh`、`name_sa`、`name_pi`、`name_bo`、`name_en`、`description`、`relation_count`、`text_id`、`properties.cbeta_id`
**search_corpus**：`results[]` → `urn`、`text_id`、`juan_num`、`title_zh`、`cbeta_id`、`snippet`、`score`
**resolve_urn**：`exists`、`text_id`、`juan`、`reader_url_absolute`
**read_passage**：`urn`、`text_id`、`cbeta_id`、`title_zh`、`juan_num`、`lang`、`content`、`char_count`
**cite**：`urn`、`reader_url`、`cbeta_id`、`title`、`juan`、`line_ref`、`cbeta_line_head`、`plain`、`bibtex`、`ris`、`csl_json`、`license`
- 實測 `cite --line T08n0235_p0749c22` → `plain: 《金剛般若波羅蜜經》(CBETA, T08, no. 235, p. 749c22)`，含 BibTeX/RIS/CSL-JSON
- `verify --file` 會並發 3 路逐句調用 `verify_quote`（每句需 ≥4 個漢字）

## 邊界與隱私

- 只讀，不需要也不接受任何密鑰。
- 查詢內容（引文、關鍵詞）會發送到 `fojin.ai` / `mcp.fojin.ai`，敏感材料不要發送。
- 經注數據只覆蓋部分經（目前《金剛般若波羅蜜經》《阿毘達磨俱舍論》），且一部注疏約有一半未被對齊。
- 核驗語料以漢文（CBETA）為主，不檢索巴利/藏/梵平行文；生僻字異體尚未折疊。
- 服務不可達時：`verify` 切換為本地檢索；`parallels` / `commentaries` / `entity` 直接報錯退出。
