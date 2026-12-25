#!/bin/sh
# 生成 deb 索引：dists/stable/main/binary-<arch>/Packages(.gz) + dists/stable/Release
#
# 注意：apt-ftparchive 必须用**相对路径**跑（Filename 字段要相对仓根，
# 否则 apt 会拼成 /repo//repo/pool/...）。
set -e
cd "$(dirname "$0")/.."

# 包目录：默认 pool/main/x（产物由 CI 从 release 下载后摆进来；
# **包本体不进这个仓** ⇒ 索引生成完要清掉）
POOL="${1:-pool/main/x}"
apt-ftparchive packages "$POOL" > /tmp/all-Packages

for a in all amd64 arm64 armhf i386; do
    d="dists/stable/main/binary-$a"
    mkdir -p "$d"
    # 按 Architecture 字段筛：架构匹配的，加上 all（架构无关）的
    awk -v want="$a" '
        BEGIN { RS = ""; FS = "\n" }
        {
            for (i = 1; i <= NF; i++) {
                if ($i ~ /^Architecture: /) {
                    split($i, x, " ")
                    if (x[2] == want || x[2] == "all") { print $0 "\n"; break }
                }
            }
        }' /tmp/all-Packages > "$d/Packages"
    gzip -9 -kf "$d/Packages"
    echo "  $d: $(grep -c '^Package:' "$d/Packages" || true) 个包"
done
rm -f /tmp/all-Packages

apt-ftparchive \
    -o APT::FTPArchive::Release::Origin=x-cmd \
    -o APT::FTPArchive::Release::Label=x-cmd \
    -o APT::FTPArchive::Release::Suite=stable \
    -o APT::FTPArchive::Release::Codename=stable \
    -o APT::FTPArchive::Release::Components=main \
    -o APT::FTPArchive::Release::Architectures=amd64,arm64,armhf,i386,all \
    release dists/stable > dists/stable/Release

echo "  dists/stable/Release"
