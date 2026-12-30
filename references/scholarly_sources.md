# 考證輔助源與學術文獻（v2.1 新增）

主四層後端（本地經庫 / CBETA API / deerpark / fojin）負責**經文與引文**；下列輔助源負責**版本校訂、目錄著錄、梵文校本、現代研究**。兩類資料層級不同，引用時必須標明，不得混作經文。

## 1. CBETA 校訂考證資料庫（`revision`）

- 網址：`https://revisiondb.cbeta.org/`
- 用途：查某行首／某經的校訂紀錄，含「修訂前／修訂後」、依據校對本、修訂類型、討論與考證、提出者與完成日期。
- 存取方式（腳本已封裝）：
  - 單筆明細：`GET /?id=36820`
  - 依行首：`POST /`，表單 `linehead=T08n0251_p0848c22&submit=搜尋`
  - 依修訂字詞：`POST /`，表單 `qt=僧莎&submit=搜尋`
- **必要請求頭**：該站有 Mod_Security 規則，需瀏覽器式 `User-Agent` 與 `Accept: text/html,...`，否則回 406。
- 輸出欄位：「修訂前」為**歷史／校訂前讀法**，「修訂後」對應現行 CBETA 正文（如 `[07][僧莎>莎婆]` 表示改「僧莎」為「莎婆」）。
- **硬性規則**：引用現行 CBETA 正文時一律以「修訂後」為準；「修訂前」只能作為異文／版本比對，不可當作定本引用。
- 常用例：`fodian.py revision T08n0251_p0848c22`；`fodian.py revision 36820 --json`；`fodian.py revision --query-text 僧莎`

## 2. DILA 佛經目錄規範資料庫（`catalog`）

- 網址：`https://authority.dila.edu.tw/catalog/`（ frameset，實際資料頁 `search.php?code=CA0002270` 或 `search.php?title=經名`）
- 用途：規範碼、CBETA 經號、藏別、作譯者、作品完成時間、**相關經典（同本異譯一覽）**、梵文經名、藏文經名、底本與校對本、作譯者歸屬研究資訊（CBC@ 連結）、各藏目錄與千字文編號。
- 解析提醒：部分欄位（梵文經名、藏文經名、底本與校對本）在 HTML 中**無冒號**，且嵌於「其他參考資料」內；腳本已特殊處理。
- 例：`fodian.py catalog T0250 --catalogs`（`--catalogs` 另查本地《開元釋教錄》《貞元新定釋教目錄》《一切經音義》《般若心經略疏小鈔》等著錄原文）。
- **層級規則**：目錄著錄是**目錄文獻**，不是經文；同本異譯、譯者歸屬的判斷須引著錄原文，並與現代學術爭議分開陳述。

## 3. GRETIL 梵文語料庫（`sanskrit`）

- 網址：`https://gretil.sub.uni-goettingen.de/gretil/`（授權 CC BY-NC-SA 4.0）
- 兩類檔案：
  - `corpustei/transformations/html/`：TEI 轉 HTML，如 `sa_prajJApAramitAhRdayasUtra.htm`（心經標準略本，未標校訂者）。
  - `1_sanskr/4_rellit/buddh/`：Vaidya 1961《Mahāyāna-sūtra-saṃgraha》校訂本，如 `bsu054_u.htm`（略本 saṃkṣiptamātṛkā, p. 97）、`bsu053_u.htm`（廣本 vistaramātṛkā, pp. 98–99）。
- 內建 registry：`heart / std`、`heart / vaidya-short`、`heart / vaidya-long`；亦可用 `--url` 指定任意 GRETIL 檔案。
- 例：`fodian.py sanskrit heart --edition vaidya-short --grep "rūpānna pṛthak"`；`fodian.py sanskrit --list`
- **硬性規則**：
  1. 梵文保留原語言 IAST，標【原文·梵文】，**不得把漢譯或自譯當梵文原文**。
  2. 梵文寫本與校本異文甚多（例如略本 *viharaty acitt'āvaraṇaḥ* 與 Vaidya 略本 *viharati cittāvaraṇaḥ*、*na prāptir n'āprāptiḥ* 與 *na prāptitvam* 等），凡言「梵本作……」必須註明校本，不得推為唯一梵文讀法。
  3. 梵文略本與玄奘漢譯高度吻合；關於《心經》「先漢後梵」或「梵→漢」的成立方向屬現代學術爭議，描述異同與判斷成立先後要分開。

## 4. 其他 DILA 輔助資源（人工查核用，尚無 CLI 封裝）

| 資源 | 入口 | 用途與層級 |
|---|---|---|
| CBETA 多語對照／《瑜伽師地論》梵漢藏對讀 | `https://cbetaonline.dila.edu.tw/`（如 `T0251D02_001`、`T0255D03_004`、`T0257D03_005`） | 梵漢藏逐段對讀、心經六譯對照；属**對讀材料**，非單一經文定本 |
| DILA 佛學現代著作集 | `https://ddc.shengyen.org/`（如聖嚴《心的經典》） | 現代著作，須標「現代解讀」，不可混作經文或古注 |
| DILA 佛學辞典 | `https://buddhaspace.org/dict/dfb/`、`.../cxy/`（丁福保、陳義孝） | 辭典釋義属**工具書**，非經文；同名詞新舊譯義須分辨 |
| 臺大佛學數位圖書館 | `https://dlbs.liberal.ntu.edu.tw/` | 現代研究書目／論文（如 Nattier、Attwood、石井公成、廖桂蘭、韓廷杰），只作學術線索 |

## 5. 本地歷代目錄／音義／校勘查法

`catalog --catalogs` 會在下列本地文獻中逐字檢索經名並給出摘錄：

- 《開元釋教錄》T2154（如 p. 0512b13「初出，與唐譯般若心經等同本」；p. 0584a07–a11「摩訶般若波羅蜜大明呪經一卷姚秦三藏鳩摩羅什譯……般若波羅蜜多心經一卷大唐三藏玄奘譯……右二經同本異譯」）
- 《開元釋教錄略出》T2155、《貞元新定釋教目錄》T2157
- 慧琳《一切經音義》T2128（如 p. 0369b22「大明呪經（前譯般若心經　慧琳音）」）
- 明．錢謙益《般若心經略疏小鈔》X0532（p. 0766c03–c19 逐字列出什、奘二譯異文）
- 民國．貢噶呼圖克圖《新譯薄伽梵母智慧到彼岸心經詮釋》B0022（p. 0229a17–a20 提要；附錄全文錄什、奘、施三本）

摘錄若需正式引用，再用 `source "<摘錄片段>"` 補 CBETA 冊頁欄行，並註明是《開元釋教錄》等**目錄／注疏**而非經文。

## 6. 校勘實務檢查清單

做版本對照時，依序確認：

1. **現行正文**：`read` / `source` 取得 CBETA 現行經文與頁欄行。
2. **校訂異文**：`revision <行首>` 查是否有校訂；不要把「修訂前」誤作定本。
3. **目錄著錄**：`catalog <經號> --catalogs` 查譯者、年代、同本異譯。
4. **梵文校本**：`sanskrit` 指明校本；核對次第與否定詞（如 *na pṛthak*、*n'āprāptiḥ*），避免凭記憶倒置梵漢次序。
5. **增益文溯源**：用 `search` 在《大品般若》T0223、《大智度論》T1509、《大般若經》T0220 等大部般若逐字回查，並用 `source` 補頁碼；查無逐字原文時如實說「未找到」，不可推為出自某經。
