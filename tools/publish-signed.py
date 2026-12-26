#!/usr/bin/env python3
"""signer 的通用动作：取工厂的包 → 签 → 传回 → 算出协议路径。

一个脚本服务五个生态（差异只在 --format 与 --sign）：

  取：   事实（x-cmd/pkgbuild 的 metadata/packages.json）里属于本格式的资产
  签：   rpm（内嵌）/ gpg（分离）/ none（deb、apk、conda 不签包）
  传：   签好的那份传回**来源 release**（工厂的跨 org ⇒ 用 App 令牌）
  收：   协议路径 → 资产的 URL

**只签该签的**：已签记录（signed.json）里存着每个版本的**指纹**
（该版本全部资产 sha256 排序后的哈希）。指纹没变 ⇒ **不重签**
（签名带时间戳 ⇒ 重签字节就变 ⇒ 资产被替换 ⇒ 客户端/CDN 缓存乱）。
跳过的版本，索引仍用**线上那份字节**来建 ⇒ 客户端拿到的与索引里记的完全一致。

**协议路径 = release 里的资产名**（最后一段一字不差）⇒ worker 那张表退化成
"同名解析"，不是要人维护的对照表。

用法：
  publish-signed.py --facts metadata/packages.json \\
      --format rpm --sign rpm \\
      --repo-owner x-cmd-pkgbuild \\
      --app-token-cmd "sh tools/app-token.sh" \\
      --stage dist/stage --out packages.json --section rpm --state signed.json
"""

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import urllib.request


def protocol_path(fmt, pkg, asset, name):
    """协议路径：客户端请求的路径（最后一段 = release 里的资产名）。"""
    if fmt == "deb":
        return f"pool/main/{pkg[0]}/{pkg}/{name}"
    if fmt == "rpm":
        return f"Packages/{name}"
    if fmt == "apk":
        # apk 的版本是 pkgver-pkgrel（我们造的都是 -r0）
        # **不带 .x-cmd-signed** —— apk 的包我们没签（签名段是 abuild 临时钥匙），
        # 客户端验的是**索引** ⇒ 路径就是那个普通名字
        return f"{asset['arch']}/{pkg}-{asset['version']}-r0.apk"
    if fmt == "pacman":
        return name
    if fmt == "conda":
        # conda 的资产名带 subdir 前缀（release 里同名会互相覆盖）⇒ 路径也带
        return f"{asset['arch']}/{name}"
    raise SystemExit(f"不认识的格式：{fmt}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise SystemExit(f"命令失败：{' '.join(cmd)}\n{r.stderr[:600]}")
    return r.stdout


def api_get(url, token=None):
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def upload(repo, tag, path, token):
    """传一个资产到 release；同名先删（GitHub 不许覆盖同名资产）。"""
    rel = api_get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", token)
    name = path.name
    for a in rel["assets"]:
        if a["name"] == name:
            run(["curl", "-fsSL", "-X", "DELETE",
                 "-H", f"Authorization: Bearer {token}",
                 "-H", "Accept: application/vnd.github+json",
                 f"https://api.github.com/repos/{repo}/releases/assets/{a['id']}"])
            break
    data = path.read_bytes()
    url = (f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets"
           f"?name={name}")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/octet-stream")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def download(url, dest, want=None, want_size=None):
    """下载 + 核对（大小先对 —— 截断的下载是最常见的错；再对 sha256）。"""
    for attempt in (1, 2):
        if not dest.exists():
            with urllib.request.urlopen(url, timeout=300) as r, open(dest, "wb") as f:
                f.write(r.read())
        if want_size and dest.stat().st_size != want_size:
            print(f"  大小不符，重下：{dest.name}")
            dest.unlink()
            continue
        if want and sha256_file(dest) != want:
            print(f"  sha256 不符，重下：{dest.name}")
            dest.unlink()
            continue
        return
    raise SystemExit(f"取不到 {url}（大小或 sha256 一直对不上）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", required=True)
    ap.add_argument("--format", required=True, choices=["deb", "rpm", "apk", "pacman", "conda"])
    ap.add_argument("--sign", default="none", choices=["none", "rpm", "gpg"])
    ap.add_argument("--repo-owner", default="x-cmd-pkgbuild")
    ap.add_argument("--app-token-cmd", default="", help="取 App 令牌的命令（跨 org 上传用）")
    ap.add_argument("--stage", default="dist/stage", help="产物落地目录（给建索引用）")
    ap.add_argument("--out", default="packages.json")
    ap.add_argument("--section", default=None, help="映射表里的一段（默认与 --format 相同）")
    ap.add_argument("--state", default="signed.json",
                    help="已签记录（包 → 版本 → 指纹 ⇒ 指纹没变就跳过，不重签）")
    args = ap.parse_args()

    facts = json.loads(pathlib.Path(args.facts).read_text())
    stage = pathlib.Path(args.stage)
    stage.mkdir(parents=True, exist_ok=True)
    section = args.section or args.format

    # 已签记录：包 → 版本 → {fingerprint, mapping, files}
    state_path = pathlib.Path(args.state)
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    signed_state = state.get(section, {})

    tokens = {}

    def token_for(repo):
        if repo not in tokens:
            if not args.app_token_cmd:
                raise SystemExit("要传回别的 org ⇒ 得给 --app-token-cmd")
            # 命令要拆成 argv（一个字符串会被当成程序名）
            tokens[repo] = run(args.app_token_cmd.split() + [repo]).strip()
        return tokens[repo]

    mapping = {}
    for pkg, p in facts.get("packages", {}).items():
        build_repo = p.get("build_repo")
        for rel in p.get("releases", []):
            tag = rel.get("tag")
            version = str(rel.get("version"))
            fp = rel.get("fingerprint", "")
            done = signed_state.get(pkg, {}).get(version)
            # 指纹没变 ⇒ 已签过 ⇒ **不重签**（重签字节会变 ⇒ 资产被替换 ⇒ 缓存乱）
            skip = bool(done and done.get("fingerprint") == fp)
            if skip:
                print(f"跳过 {pkg} {version}（指纹没变，已签过）")
                mapping.update(done.get("mapping") or {})

            files = {}
            for asset in rel.get("assets", []):
                if asset.get("format") != args.format:
                    continue
                fn = asset["file"]
                plain_url = asset.get("download")

                if skip:
                    # 取**发布**那份（客户端拿到的就是它 ⇒ 索引哈希与客户端一致）
                    rec = (done.get("files") or {}).get(fn) or {}
                    url = rec.get("published") or plain_url
                    dest = stage / url.rsplit("/", 1)[-1]
                    if not dest.exists():
                        print(f"取 {pkg} {version} {dest.name}（已发布那份）")
                        download(url, dest)
                    out_name = dest.name
                    out_url = url
                else:
                    dest = stage / fn
                    print(f"取 {pkg} {version} {fn}")
                    download(plain_url, dest, asset.get("sha256"), asset.get("size"))
                    out_name = fn
                    out_url = plain_url

                a2 = dict(asset)
                a2["version"] = rel.get("version")

                if not skip and args.sign == "rpm":
                    # rpm 的签名**在包里面** ⇒ 另存一份签好的，包名带标记
                    keyuid = os.environ.get("SIGN_KEYUID", "")
                    if not keyuid:
                        raise SystemExit("要签 rpm ⇒ 得给 SIGN_KEYUID（钥匙的 uid）")
                    out_name = fn.rsplit(".", 1)[0] + ".x-cmd-signed." + fn.rsplit(".", 1)[1]
                    signed = stage / out_name
                    run(["rpm", "--define", "_signature gpg", "--define", f"_gpg_name {keyuid}",
                         "--define", "__gpg /usr/bin/gpg",
                         "--define", "_gpg_path " + os.environ.get("GNUPGHOME", ""),
                         "--addsign", str(dest)])
                    signed.write_bytes(dest.read_bytes())
                    print(f"传 {pkg} {out_name} → {build_repo}")
                    res = upload(build_repo, tag, signed, token_for(build_repo))
                    out_url = res["browser_download_url"]
                elif not skip and args.sign == "gpg":
                    # 分离签名（pacman）：**包本身不签名**，签名是 <包名>.sig
                    sig = stage / (fn + ".sig")
                    run(["gpg", "--batch", "--yes", "-u", os.environ.get("SIGN_FPR", ""),
                         "--detach-sign", "-o", str(sig), str(dest)])
                    print(f"传 {pkg} {sig.name} → {build_repo}")
                    res = upload(build_repo, tag, sig, token_for(build_repo))
                    sig_url = res["browser_download_url"]

                path_key = protocol_path(args.format, pkg, a2, out_name)
                mapping[path_key] = out_url
                if not skip and args.sign == "gpg":
                    # 客户端按 <包名>.sig 找签名 ⇒ 那一项也得能取到
                    mapping[path_key + ".sig"] = sig_url

                files[fn] = {"plain": plain_url, "published": out_url}

            if not skip:
                signed_state.setdefault(pkg, {})[version] = {
                    "fingerprint": fp,
                    "mapping": {k: v for k, v in mapping.items()
                                if k.split("/")[-1].startswith(pkg)},
                    "files": files,
                }

    # 映射表：合并（历史条目留着）但**只留本生态格式的键**
    keep = {
        "deb": (".deb",),
        "rpm": (".rpm",),
        "apk": (".apk",),
        "pacman": (".pkg.tar.zst", ".pkg.tar.zst.sig"),
        "conda": (".conda",),
    }[args.format]
    out = pathlib.Path(args.out)
    doc = json.loads(out.read_text()) if out.exists() else {}
    old_map = {k: v for k, v in doc.get(section, {}).items() if k.endswith(keep)}
    old_map.update(mapping)
    doc[section] = dict(sorted(old_map.items()))
    out.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"映射 {len(mapping)} 条（{section}）")

    state[section] = signed_state
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    print(f"已签记录 → {state_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
