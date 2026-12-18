# 變更記錄

本檔案記錄 fodian 的重要變更。版本號採 [語意化版本](https://semver.org/lang/zh-TW/)，格式參考 [Keep a Changelog](https://keepachangelog.com/zh-TW/1.1.0/)。

## [Unreleased] — 2026-12-18

### 變更
- 配套手冊更名為《佛典深度研究提示詞參考》，`handbook/` 內檔案改為 `佛典深度研究提示詞參考_v4.5.md`（v4.4 舊名已移除）。
- v4.5 卷首宗旨表述濃縮為「深入經藏智慧如海」，增列願景「中華文化全景呈現」；內容仍為 27 條提示詞、12 條引擎規則、16 項校驗閘門、5 種工作流、地理圖志附錄。
- README.md／README.en.md／CHANGELOG.md 的連結與說明同步更新。

### 新增
- `install.sh` 安裝時排除 `handbook/`，手冊僅留在倉庫，不進入技能目錄；腳本註解轉為繁體。
- `references/canon_codes.md` 換用 CBETA 官方《經文格式說明》完整藏經代碼表：41 個代碼，逐項列出典籍中英全名、略稱／別稱、校勘略符與紙本資訊，並收錄【CB】與 `-CB` 略符規則；修正舊表代碼對應錯誤（如 `P` 實為永樂北藏），使用示例改為本技能實際 CLI 語法。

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
