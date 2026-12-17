#!/usr/bin/env bash
# fodian 安装脚本：把本技能复制到 Agent 的 skills 目录
# 用法：bash install.sh [目标目录]
# 默认安装到 ~/.workbuddy-ai/skills/fodian（WorkBuddy）
# 其他环境示例：bash install.sh ~/.claude/skills/fodian
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$HOME/.workbuddy-ai/skills/fodian}"

if [ "$HERE" = "$TARGET" ]; then
  echo "already in place: $TARGET"
else
  mkdir -p "$(dirname "$TARGET")"
  rm -rf "$TARGET"
  cp -R "$HERE" "$TARGET"
  # 从 git clone 安装时，不把版本库与 CI 配置带进技能目录
  rm -rf "$TARGET/.git" "$TARGET/.github"
  echo "installed -> $TARGET"
fi

echo
echo "checking environment..."
python3 "$TARGET/scripts/fodian.py" doctor || true
echo
echo "next steps:"
echo "  1) pip install requests aiohttp        # 若 doctor 提示缺依赖"
echo "  2) 本地经库（可选但推荐）见 references/local_library.md，默认路径 ~/佛经库"
echo "  3) 回归测试：python3 $TARGET/scripts/selftest.py"
