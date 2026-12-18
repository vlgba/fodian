#!/usr/bin/env bash
# fodian 安裝腳本：把本技能複製到 Agent 的 skills 目錄
# 用法：bash install.sh [目標目錄]
# 預設安裝到 ~/.workbuddy-ai/skills/fodian（WorkBuddy）
# 其他環境範例：bash install.sh ~/.claude/skills/fodian
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$HOME/.workbuddy-ai/skills/fodian}"

if [ "$HERE" = "$TARGET" ]; then
  echo "already in place: $TARGET"
else
  mkdir -p "$(dirname "$TARGET")"
  rm -rf "$TARGET"
  cp -R "$HERE" "$TARGET"
  # 從 git clone 安裝時，不把版本庫、CI 設定與配套手冊帶進技能目錄
  rm -rf "$TARGET/.git" "$TARGET/.github" "$TARGET/handbook"
  echo "installed -> $TARGET"
fi

echo
echo "checking environment..."
python3 "$TARGET/scripts/fodian.py" doctor || true
echo
echo "next steps:"
echo "  1) pip install requests aiohttp        # 若 doctor 提示缺依賴"
echo "  2) 本地經庫（可選但推薦）見 references/local_library.md，預設路徑 ~/佛经库"
echo "  3) 回歸測試：python3 $TARGET/scripts/selftest.py"
