#!/bin/sh
# 断言：命令能跑起来，且 --version 的输出里含期望的串。
#
#   assert-version.sh <命令> <期望串>
#
# 例：assert-version.sh spinip 0.4.1
set -e

cmd="${1:?用法：assert-version.sh <命令> <期望串>}"
want="${2:?用法：assert-version.sh <命令> <期望串>}"

if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "FAIL: 命令不存在：$cmd" >&2
    exit 1
fi

out="$("$cmd" --version 2>&1)" || {
    echo "FAIL: $cmd --version 跑不起来（退出码非 0）" >&2
    echo "  输出：$out" >&2
    exit 1
}

case "$out" in
    *"$want"*)
        echo "OK: $cmd --version → $out" ;;
    *)
        echo "FAIL: $cmd --version 的输出里没有 '$want'" >&2
        echo "  实际：$out" >&2
        exit 1 ;;
esac
