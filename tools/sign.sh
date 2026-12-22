#!/bin/sh
# 用仓里的 GPG 密钥给指定文件签名。
#
# 用法：sign.sh <detach|clear> <输出> <被签文件> [...]
#   detach → detached 签名（rpm 的 repomd.xml.asc、pacman 的 .db.tar.gz.sig）
#   clear  → clearsign（deb 的 InRelease）
#
# 密钥来自 environment 级 secret X_CMD_SIGN_KEY（armored 私钥），
# 导入 keyring 后立刻删掉临时文件；runner 是临时的，keyring 随之消失。
set -e

: "${X_CMD_SIGN_KEY:?缺少 X_CMD_SIGN_KEY secret}"

umask 077
printf '%s' "$X_CMD_SIGN_KEY" > /tmp/xcmd-key.asc
gpg --batch --import /tmp/xcmd-key.asc
rm -f /tmp/xcmd-key.asc

FPR=$(gpg --batch --list-secret-keys --with-colons | awk -F: '/^fpr:/ {print $10; exit}')
[ -n "$FPR" ] || { echo "取不到密钥指纹" >&2; exit 1; }
echo "签名钥匙：$FPR"

MODE="$1"; shift
[ $# -ge 2 ] || { echo "用法：sign.sh <detach|clear> <输出> <被签文件> [...]" >&2; exit 1; }

while [ $# -ge 2 ]; do
    out="$1"; in="$2"; shift 2
    case "$MODE" in
        detach) gpg --batch --yes -u "$FPR" --armor --detach-sign -o "$out" "$in" ;;
        clear)  gpg --batch --yes -u "$FPR" --clearsign -o "$out" "$in" ;;
        *) echo "模式要 detach 或 clear" >&2; exit 1 ;;
    esac
    echo "  签了 $in → $out"
done
