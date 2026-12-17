# CBETA API 端點完整文檔

**Base URL**: `https://cbdata.dila.edu.tw/stable/`（官方新端點，優先使用）
**備用 URL**: `https://api.cbetaonline.cn`（舊端點，部分網絡可用）
**API 版本**: 3.6.9
**資料版本**: 2026.R3

---

## 目錄

1. [搜索類 API](#搜索類-api)
2. [佛典類 API](#佛典類-api)
3. [行內容類 API](#行內容類-api)
4. [目錄類 API](#目錄類-api)
5. [工具類 API](#工具類-api)
6. [導出類 API](#導出類-api)
7. [伺服器類 API](#伺服器類-api)

---

## 搜索類 API

### 1. 全文搜索 `/search`

**狀態**: ✅ 正常工作

**參數**:
| 參數名 | 必填 | 說明 |
|--------|------|------|
| q | 必須 | 搜尋字詞，可含組字式 |
| rows | 可選 | 每頁筆數，預設20 |
| start | 可選 | 分頁起始位置，預設0 |
| order | 可選 | 排序欄位，最多5個 |
| fields | 可選 | 指定回傳欄位 |
| canon | 可選 | 藏經篩選 (T, X, K 等) |
| category | 可選 | 部類篩選 |
| dynasty | 可選 | 朝代篩選 |
| work | 可選 | 佛典編號 |

---

### 2. 布爾搜索 `/search/extended`

**狀態**: ✅ 正常工作

**語法**:
| 運算 | 格式 | 示例 |
|------|------|------|
| AND | `"詞1" "詞2"` | `"般若" "金剛"` |
| OR | `"詞1" | "詞2"` | `"波羅蜜" | "波羅密"` |
| NOT | `"詞1" !"排除"` | `"迦葉" !"迦葉佛"` |
| NEAR | `"詞1" NEAR/n "詞2"` | `"老子" NEAR/7 "道"` |

---

### 3. 模糊搜索 `/search/fuzzy`

**狀態**: ❌ 新API不可用（返回404）

**替代方案**: 使用標準 `/search` 端點即可

---

### 5. KWIC 搜索 `/search/kwic`

**狀態**: ✅ 正常工作（端點已修正）

**功能**: 關鍵詞上下文搜索，需指定 work 和 juan

**參數**:
| 參數名 | 必填 | 說明 |
|--------|------|------|
| q | 必須 | 搜索關鍵字（建議使用繁體） |
| work | 必須 | 佛典編號 |
| juan | 必須 | 卷號 |
| note | 可選 | 0:不含夾注, 1:含夾注(默認) |
| mark | 可選 | 0:不加標記(默認), 1:加mark標記 |

**NEAR 搜索**: `"詞1" NEAR/n "詞2"`

**示例URL**:
```
https://cbdata.dila.edu.tw/stable/search/kwic?work=T0235&juan=1&q=應無所住
```

---

### 5a. 卷內 KWIC `/kwic/juan`

**功能**: 指定卷號的 KWIC 搜索，支持 NEAR 語法

**參數**:
| 參數名 | 必填 | 說明 |
|--------|------|------|
| q | 必須 | 搜索關鍵字（支持 NEAR 語法） |
| work | 必須 | 佛典編號 |
| juan | 必須 | 卷號 |
| mark | 可選 | 0:不加標記(默認), 1:加mark標記 |

**返回字段**:
- `linehead`: 行首信息
- `text`: 關鍵詞上下文文本
- `keyword`: 匹配的關鍵詞

**NEAR 語法示例**:
```
"老子" NEAR/7 "道"   # 查找兩詞相距7行內
"般若" NEAR/10 "金剛" # 查找兩詞相距10行內
```

---

### 5b. 擴展 KWIC `/kwic/extended`

**功能**: 多關鍵詞 KWIC 搜索

**參數**:
| 參數名 | 必填 | 說明 |
|--------|------|------|
| q | 必須 | 多關鍵詞數組（逗點分隔） |
| work | 可選 | 佛典編號 |
| around | 可選 | 上下文行數（默認10） |

**返回字段**:
- 關鍵詞列表及各自上下文
- 合併後的完整上下文片段

---

### 6. 經目搜索 `/search/toc`

**參數**: q, rows
**用途**: 搜索佛典目錄結構

---

### 7. 標題搜索 `/search/title`

**參數**: q, rows
**用途**: 按標題搜索佛典

---

### 8. 注釋搜索 `/search/notes`

**參數**: q, rows
**用途**: 搜索注釋/夾注內容

---

### 9. 異體字搜索 `/search/variants`

**參數**: q
**返回**: 該字的異體字及出現次數

---

### 10. 相似文本 `/search/similar`

**參數**: work
**用途**: 查找相似佛典

---

### 11. 分面統計 `/search/facet`

**參數**: q, by(canon/category/dynasty)
**用途**: 統計分布情況

---

## 佛典類 API

### 1. 佛典信息 `/works`

**參數**: work (佛典編號)

**返回字段**:
| 字段 | 說明 |
|------|------|
| work | 佛典編號 |
| title | 佛典題名 |
| category | 所屬部類 |
| byline | 作譯者行 |
| creators | 作者/譯者列表 |
| time_dynasty | 成立朝代 |
| time_from | 起始年代 |
| time_to | 結束年代 |
| cjk_chars | 中日韓文字數 |
| juan | 卷數 |
| places | 成立地點 |

---

### 2. 佛典目錄 `/works/toc`

**參數**: work
**返回**: 樹狀目錄結構 (title, juan, lb, children)

---

### 3. 卷列表 `/juans`

**參數**: work
**返回**: 該佛典所有卷信息

---

### 4. 卷定位 `/juans/goto`

**參數**:
| 參數名 | 說明 |
|--------|------|
| canon | 藏經代碼 |
| work | 經號 |
| juan | 卷數 |
| page | 頁數 |
| col | 欄 (a/b/c) |
| line | 行數 |
| linehead | 行首信息 |

**返回**: 起始行號 (linehead)

**快速代碼**:
| 代碼 | 經典 |
|------|------|
| DA | 長阿含 |
| SA | 雜阿含 |
| MA | 中阿含 |
| SN | 相應部 |

---

### 5. 字數統計 `/works/word_count`

**參數**: work
**返回**: 字數統計信息

---

## 行內容類 API

### `/lines`

**參數**:
| 參數名 | 說明 |
|--------|------|
| linehead | 單行行首 |
| linehead_start | 起始行首 |
| linehead_end | 結束行首 |
| before | 包含前幾行 |
| after | 包含後幾行 |

**返回字段**:
- `linehead`: 行首信息
- `html`: 該行文字（有注解會有anchor標記）
- `notes`: 注解

---

## 目錄類 API

### 1. 目錄條目 `/catalog_entry`

**參數**: entry (如 T01n0001)

---

### 2. 部類查詢 `/category`

**參數**: category (部類名稱)

---

## 工具類 API

### 1. 簡繁轉換 `/chinese_tools/sc2tc`

**參數**: q (簡體文本)
**返回**: 純文本（繁體）

---

### 2. 自動分詞 `/word_seg2`

**參數**: payload (待分詞文本)
**返回**: `{"segmented": "分詞結果"}`

---

## 導出類 API

### 1. 全部佛典 `/export/all_works`

**返回**: JSON數組，每項含 work, title, juans

**數量**: 4,868 部佛典

**用途**: 獲取完整佛典列表用於統計分析

---

### 2. 全部作譯者 `/export/all_creators`

**返回**: JSON，含 num_found, results

**用途**: 獲取作譯者基本信息列表

---

### 3. 作譯者(含別名) `/export/all_creators2`

**返回**: JSON，含 regular_name, aliases_all

**用途**: 獲取作譯者及其別名（如鳩摩羅什/童壽）

**示例返回**:
```json
{
  "regular_name": "鳩摩羅什",
  "aliases_all": ["童壽", "Kumārajīva"]
}
```

---

### 4. 朝代統計 `/export/dynasty`

**返回**: CSV格式字符串

**用途**: 獲取各朝代佛典數量統計

---

### 5. 朝代-作品關聯 `/export/dynasty_works`

**返回**: JSON，朝代與作品的關聯數據

**用途**: 分析各朝代翻譯/撰述情況

---

### 6. 檢查清單 `/export/check_list`

**參數**: canon (如 J)

**返回**: CSV文件

**用途**: 導出某藏經的檢查清單

---

## 伺服器類 API

### 1. 健康檢查 `/health`

**返回**: JSON狀態信息

---

### 2. 統計報表 `/report/total`

**返回**:
- `works_all`: 總佛典數 (4868)
- `juans_all`: 總卷數 (21955)
- `cjk_chars_all`: 總字數

---

### 3. 數據變更 `/changes`

**參數**: work (可選)
**返回**: 數據變更歷史

---

*文檔生成時間: 2026-04-16*