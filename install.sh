#!/usr/bin/env bash
# fodian 安裝腳本：把本技能複製到 Agent 的 skills 目錄
# 用法：bash install.sh [目標目錄]
# 預設目標動態判定：優先 ~/.workbuddy/skills/fodian（WorkBuddy 現行路徑），
#   僅當該 skills 目錄不存在時才退回舊版 ~/.workbuddy-ai/skills/fodian。
#   亦可用 FODIAN_HOME 環境變量或第一個參數明確指定。
# 其他環境範例：bash install.sh ~/.claude/skills/fodian
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

default_target() {
  if [ -n "${FODIAN_HOME:-}" ]; then
    printf '%s' "$FODIAN_HOME"
  elif [ -d "$HOME/.workbuddy/skills" ] || [ ! -d "$HOME/.workbuddy-ai/skills" ]; then
    printf '%s' "$HOME/.workbuddy/skills/fodian"
  else
    printf '%s' "$HOME/.workbuddy-ai/skills/fodian"
  fi
}

# 只印出解析後的目標路徑，不做安裝（供文件與自檢使用）
if [ "${1:-}" = "--print-target" ]; then
  if [ "$#" -gt 1 ]; then
    printf '%s\n' "$2"
  else
    default_target
    printf '\n'
  fi
  exit 0
fi

TARGET="${1:-$(default_target)}"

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
