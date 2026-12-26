#!/usr/bin/env bash
# 唯一测试入口：lint + 自测（判定层/静态断言/探针契约/文档链接/附件哈希/中英文空格），退出码 0 全绿。
# 用法：scripts/test.sh [--no-lint]（缺 uvx 或临时排查时跳过 lint）
set -uo pipefail

ROOT=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
RUN_LINT=1
for arg in "$@"; do
  case $arg in
    --no-lint) RUN_LINT=0 ;;
    -h|--help)
      awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
      exit 0 ;;
    *) echo "test.sh：未知参数 $arg" >&2; exit 2 ;;
  esac
done

failed=0
step() {
  label=$1
  shift
  printf '== %s\n' "$label"
  if "$@"; then
    printf '   ok   %s\n' "$label"
  else
    printf '   FAIL %s\n' "$label"
    failed=$((failed + 1))
  fi
}

if [ "$RUN_LINT" -eq 1 ]; then
  if ! command -v uvx >/dev/null 2>&1; then
    echo "test.sh：需要 uvx 跑 lint（或用 --no-lint 跳过）" >&2
    exit 2
  fi
  # 钉死版本，与 .github/workflows/security.yml 同步；规则只选「一定是 bug」那一档。
  lint_shell() { uvx --from shellcheck-py==0.12.0.1 shellcheck -S warning "$ROOT"/scripts/*.sh "$ROOT"/scripts/tests/*.sh; }
  lint_python() { uvx ruff check --select E9,F63,F7,F82,F401 "$ROOT"/scripts; }
  step 'shellcheck 无警告' lint_shell
  step 'ruff 无未定义名/语法错/多余 import' lint_python
fi

step '判定层构造数据自测' python3 "$ROOT/scripts/tests/layout-verdict.test.py"
step '静态断言读清单自测' bash "$ROOT/scripts/tests/header-static-check.test.sh"
step '探针端到端契约测试' bash "$ROOT/scripts/tests/measure-layout.test.sh"
step '文档相对链接可解析' python3 "$ROOT/scripts/check-doc-links.py"
step '文章附件来源哈希无漂移' python3 "$ROOT/scripts/check-attachments.py"
step '中英文空格检查自测' python3 "$ROOT/scripts/tests/check-cjk-spacing.test.py"
step '正文中英文空格检查' python3 "$ROOT/scripts/check-cjk-spacing.py" "$ROOT/content"

if [ "$failed" -ne 0 ]; then
  printf '\n%d 步失败\n' "$failed" >&2
  exit 1
fi
printf '\n全部通过\n'
