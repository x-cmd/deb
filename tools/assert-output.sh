#!/bin/sh
# 断言：命令能跑起来，且 stdout 里含期望的串。
#
#   assert-output.sh <期望串> <命令> [参数...]
#
# 例：assert-output.sh 簡體中文 zhhz --from cn-s --to cn-tw
set -e

want="${1:?用法：assert-output.sh <期望串> <命令> [参数...]}"
shift

if ! command -v "$1" >/dev/null 2>&1; then
    echo "FAIL: 命令不存在：$1" >&2
    exit 1
fi

out="$("$@" 2>&1)" || {
    echo "FAIL: $* 跑不起来（退出码非 0）" >&2
    echo "  输出：$out" >&2
    exit 1
}

case "$out" in
    *"$want"*)
        echo "OK: $* → $out" ;;
    *)
        echo "FAIL: $* 的输出里没有 '$want'" >&2
        echo "  实际：$out" >&2
        exit 1 ;;
esac
