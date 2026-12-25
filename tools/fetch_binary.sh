#!/usr/bin/env bash
# 取上游产物里的那个可执行文件。
#
#   fetch_binary.sh <url> <sha256> <包名> <输出文件>
#
# 上游归档有三种布局，都得认：
#   bin/<name>              常规（zhhz）
#   <dir>/<name> + LICENSE   顶层一个目录（spinip）
#   <name>                  顶层单个文件（token-actuary）
#
# 裸二进制（url 直接指向文件）也认。
set -euo pipefail

url="${1:?用法：fetch_binary.sh <url> <sha256> <包名> <输出文件>}"
sha="${2:?}"
name="${3:?}"
out="${4:?}"

case "$out" in
  /*) ;;
  *) out="$PWD/$out" ;;
esac

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

archive="$WORK/archive"
if command -v curl >/dev/null 2>&1; then
    curl -fsSL --http1.1 --retry 3 --retry-delay 2 -o "$archive" "$url"
elif command -v wget >/dev/null 2>&1; then
    wget -q -O "$archive" "$url"
else
    echo "需要 curl 或 wget" >&2
    exit 1
fi

echo "$sha  $archive" | sha256sum -c - >/dev/null || {
    echo "上游产物校验和不符：$url" >&2
    exit 1
}

extract_dir="$WORK/x"
mkdir -p "$extract_dir"
case "$archive" in
  # file 命令更可靠：按内容判断，而不是按扩展名
  *)
    if tar tf "$archive" >/dev/null 2>&1; then
        tar xf "$archive" -C "$extract_dir"
    elif unzip -l "$archive" >/dev/null 2>&1; then
        unzip -q "$archive" -d "$extract_dir"
    else
        mkdir -p "$extract_dir/raw"
        cp "$archive" "$extract_dir/raw/$name"
    fi
    ;;
esac

# 挑出那个二进制：
#   1) 同名（<名> 或 <名>.exe）
#   2) 名字里含包名、且可执行
#   3) 唯一的可执行文件
# macOS 打的包里有 ._ 资源叉（也是 755），一律跳过 —— 否则会挑中它
pick=""
pick="$(find "$extract_dir" -type f \( -name "$name" -o -name "$name.exe" \) ! -name '._*' 2>/dev/null | head -1 || true)"
if [ -z "$pick" ]; then
  pick="$(find "$extract_dir" -type f -perm -u+x ! -name '._*' -name "*${name}*" 2>/dev/null | head -1 || true)"
fi
if [ -z "$pick" ]; then
  exes="$(find "$extract_dir" -type f -perm -u+x ! -name '._*' 2>/dev/null || true)"
  count="$(printf '%s\n' "$exes" | grep -c . || true)"
  if [ "$count" -eq 1 ]; then
    pick="$(printf '%s\n' "$exes" | head -1)"
  elif [ "$count" -gt 1 ]; then
    # 多个：取最大的那个（可执行文件里通常是主体）
    pick="$(printf '%s\n' "$exes" | xargs -r ls -S 2>/dev/null | head -1 || true)"
  fi
fi
if [ -z "$pick" ]; then
  pick="$(find "$extract_dir" -type f -size +10k ! -name '._*' 2>/dev/null | head -1 || true)"
fi
[ -n "$pick" ] || { echo "$url 里找不到可执行文件" >&2; exit 1; }

mkdir -p "$(dirname "$out")"
cp "$pick" "$out"
chmod +x "$out"
echo "取到二进制：$out（$(wc -c < "$out" | tr -d ' ') 字节，来源 $pick）"
