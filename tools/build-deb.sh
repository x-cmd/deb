#!/bin/sh
# 从 x-cmd/x-cmd 的源码打一个 x-cmd 的 deb。
#
# 原理：x-cmd/x-cmd 仓里存的就是**构建好的树**（X、mod/、adv/、.x-cmd/metadata/），
# 所以不需要复刻 x-bash/version 的构建 —— 把树打包成 allinone.tgz 即可。
#
# deb 的内容与现有的 x-cmd_0.9.9_all.deb 一致：
#   debian-binary   "2.0"
#   control.tar.xz  Package/Version/Architecture/Maintainer/Description/Homepage
#   data.tar.xz     ./.<version_sum>.tgz     ← allinone，文件名是内容的版本哈希
#
# 用法（在 ubuntu 容器里跑，ar 必须是 GNU 的）：
#   build-deb.sh <version> <outdir>
set -e

VER="${1:?用法：build-deb.sh <version> <outdir>}"
OUT="${2:?用法：build-deb.sh <version> <outdir>}"

SRC_URL="https://github.com/x-cmd/x-cmd/archive/refs/tags/v${VER}.tar.gz"
WORK=/tmp/xcmd-deb
rm -rf "$WORK"
mkdir -p "$WORK/src" "$WORK/pkg/DEBIAN"

echo "== 下载源码 $SRC_URL"
curl -fsSL -o "$WORK/src.tgz" "$SRC_URL"
tar xzf "$WORK/src.tgz" -C "$WORK/src"
TREE=$(find "$WORK/src" -maxdepth 1 -mindepth 1 -type d | head -1)
[ -n "$TREE" ] || { echo "源码解包失败" >&2; exit 1; }

echo "== 打包 allinone"
tar czf "$WORK/allinone.tgz" -C "$TREE" --exclude=.git .

# 版本哈希：.x-cmd/metadata/version_sum 里存的是赋值语句
#   ___X_CMD_VERSION_SUM=<完整哈希>
# deb 里的文件名取**前 8 位**（与 0.9.9 的 x-cmd_0.9.9_all.deb 一致：.43e6b44a.tgz）
HASH=$(sed -n 's/^___X_CMD_VERSION_SUM=//p' "$TREE/.x-cmd/metadata/version_sum" 2>/dev/null \
       | head -1 | cut -c1-8)
[ -n "$HASH" ] || { echo "取不到 version_sum" >&2; exit 1; }
echo "   version_sum = $HASH"

echo "== 组装 deb"
mkdir -p "$WORK/pkg/data"
cp "$WORK/allinone.tgz" "$WORK/pkg/data/.$HASH.tgz"
tar cJf "$WORK/pkg/data.tar.xz" -C "$WORK/pkg/data" .

cat > "$WORK/pkg/DEBIAN/control" <<EOF
Package: x-cmd
Version: $VER
Architecture: all
Maintainer: Li Junhao <l@x-cmd.com>
Description: Ultimate Integration of POSIX SHELL AWK. A super weapon built for the super engineer
Homepage: https://www.x-cmd.com
EOF
tar cJf "$WORK/pkg/control.tar.xz" -C "$WORK/pkg/DEBIAN" control
echo "2.0" > "$WORK/pkg/debian-binary"

mkdir -p "$OUT"
# GNU ar（dpkg 的格式要求）—— 在容器里跑就是为了这个
ar rcs "$OUT/x-cmd_${VER}_all.deb" \
    "$WORK/pkg/debian-binary" "$WORK/pkg/control.tar.xz" "$WORK/pkg/data.tar.xz"

echo "== 产出 $OUT/x-cmd_${VER}_all.deb ($(wc -c < "$OUT/x-cmd_${VER}_all.deb") 字节)"
