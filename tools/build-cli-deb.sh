#!/bin/sh
# 打一个通用 CLI 的 deb（不是 x-cmd 本身的那种 allinone 包）。
#
#   build-cli-deb.sh <包名> <版本> <架构> <上游 URL> <sha256> <输出目录> [描述]
#
#   包名      spinip
#   版本      0.3.0
#   架构      amd64 | arm64 | all
#   上游      release 里的产物 URL（tarball / zip / 裸二进制都行）
#   sha256    上游产物的校验和
#   输出目录  dist/
#   描述      一句话（默认用包名）
#
# 产物名：<包名>_<版本>_<架构>.deb
#
# 注意：这里**不签名**。签名要生态的私钥（CI 里才有），
# 没有私钥时客户端需要 --allow-untrusted / trusted=yes。
set -e

name="$1"; version="$2"; arch="$3"; url="$4"; sha="$5"; out="$6"; desc="${7:-$name}"

for v in "$name" "$version" "$arch" "$url" "$sha" "$out"; do
  [ -n "$v" ] || { echo "用法：build-cli-deb.sh <包名> <版本> <架构> <URL> <sha256> <输出目录> [描述]" >&2; exit 1; }
done

case "$out" in
  /*) ;;
  *) out="$PWD/$out" ;;
esac
mkdir -p "$out"

WORK=/tmp/cli-deb
rm -rf "$WORK"
mkdir -p "$WORK/pkg/DEBIAN" "$WORK/pkg/data/usr/bin"

# 取上游产物里的二进制 —— 三种归档布局都认（bin/<名> / <目录>/<名> / <名>）
bash /tools/fetch_binary.sh "$url" "$sha" "$name" "$WORK/bin"
cp "$WORK/bin" "$WORK/pkg/data/usr/bin/$name"
chmod 755 "$WORK/pkg/data/usr/bin/$name"

cat > "$WORK/pkg/DEBIAN/control" <<EOF
Package: $name
Version: $version
Architecture: $arch
Maintainer: Li Junhao <l@x-cmd.com>
Section: utils
Priority: optional
Description: $desc
Homepage: https://www.x-cmd.com
EOF

tar cJf "$WORK/pkg/control.tar.xz" -C "$WORK/pkg/DEBIAN" control
tar cJf "$WORK/pkg/data.tar.xz" -C "$WORK/pkg/data" .
echo "2.0" > "$WORK/pkg/debian-binary"

# GNU ar（dpkg 的格式要求）—— 在 debian 容器里跑就是为了这个
ar rcs "$out/${name}_${version}_${arch}.deb" \
    "$WORK/pkg/debian-binary" "$WORK/pkg/control.tar.xz" "$WORK/pkg/data.tar.xz"

echo "产出 $out/${name}_${version}_${arch}.deb ($(wc -c < "$out/${name}_${version}_${arch}.deb") 字节)"
