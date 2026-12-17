# 本地经库说明（~/佛经库）

由 `dazangjing-skill` 工具链从 CBETA 官方 XML P5 生成，`fodian.py` 的 `search / source / read / info` 离线路径直接读取它。

## 目录结构

```
~/佛经库/                       （可用环境变量 CBETA_HOME 覆盖）
├── cbeta-xml/     2.0G   CBETA 官方原始 XML（按部类分目录，如 T/T08/T08n0235.xml）
├── 经文/           774M   5039 部干净繁体文本：经文/<部类>/<经号>_<经名>.txt
├── catalog.tsv           总目录：部类 部类名 经号 经名 译著 卷数 文件 文件字节数
├── 工具/cbeta_gaiji/     生僻字对照表 cbeta_gaiji.csv（31667 条）
└── scripts/              convert.py / build_catalog.py / search.py
```

## 经号映射

- 本地文件与 `catalog.tsv` 的经号是 CBETA 册号形式：`T08n0235`、`X01n0001`、`J01nA042`
- deerpark 的 work_id 去掉册号：`T0235`、`X0001`、`JA042`（`fodian.py` 自动转换）

## 转换脚本已修复的两个问题

1. `convert.py` 写目录时 `len(text)` 为 int 无法 `join` → 已改为 `str(len(text))`
2. CBETA XML 源文件在 `<lb>` 行号前带源码换行，原脚本丢掉 `<lb>` 却保留 `\n`，导致经文被断成半句（整句检索漏命中）→ 已在 `render()` 中清除文本节点换行

## 重建 / 更新

```bash
# 更新 XML 底本（GitHub 直连慢时可用镜像下载 tarball 后覆盖 cbeta-xml/）
cd ~/佛经库/cbeta-xml && git pull

# 重新生成文本与目录（约 1 分钟）
cd ~/佛经库 && python3 scripts/convert.py && python3 scripts/build_catalog.py

# 自检
python3 ~/.workbuddy-ai/skills/fodian/scripts/fodian.py doctor
```

注意：`convert.py` 已修好，若从上游重新拉取脚本，需要重新打上上述两个补丁（`fodian/scripts` 不含转换脚本，转换脚本在 `~/佛经库/scripts/` 与 `dazangjing/scripts/`）。
