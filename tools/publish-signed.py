#!/usr/bin/env python3
"""signer 的通用动作：取工厂的包 → 签 → 传回来源 release → 算出协议路径。

一个脚本服务五个生态（差异只在 --format 与 --sign）：

  取：   事实（x-cmd/pkgbuild 的 metadata/packages.json）里属于本格式的资产
  签：   rpm（rpm --addsign）/ gpg（分离签名）/ none（deb、apk、conda 不签包）
  传：   签好的那份传回**来源 release**（工厂的跨 org ⇒ 用 App 令牌）
  收：   协议路径 → 资产的 URL（deb 的 pool 结构、rpm 的 Packages/、…）

**协议路径一个字不变**（客户端按索引里的 location/%FILENAME% 来取），
只有字节是签过的 ⇒ 客户端照旧按原路径取，哈希与签名都对得上。

用法：
  publish-signed.py --facts metadata/packages.json \\
      --format rpm --sign rpm \\
      --repo-owner x-cmd-pkgbuild \\
      --app-token-cmd "sh tools/app-token.sh" \\
      --stage dist/pkgs --out packages.json --section rpm
"""

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

# 协议路径的规则（各生态的推导 —— 事实里没有这些）
def protocol_path(fmt, pkg, asset, orig_name):
    if fmt == "deb":
        return f"pool/main/{pkg[0]}/{pkg}/{orig_name}"
    if fmt == "rpm":
        return f"Packages/{orig_name}"
    if fmt == "apk":
        # apk 的版本是 pkgver-pkgrel（我们造的都是 -r0）⇒ 路径里带 -r0
        # **不带 .x-cmd-signed** —— apk 的包我们没签（签名段是 abuild 临时钥匙），
        # 客户端验的是**索引** ⇒ 路径就是那个普通名字
        return f"{asset['arch']}/{pkg}-{asset['version']}-r0.apk"
    if fmt == "pacman":
        return orig_name
    if fmt == "conda":
        # conda 的资产名带 subdir 前缀（release 里同名会互相覆盖）
        # ⇒ 路径也带前缀：<subdir>/<资产名>
        sub = asset["arch"]
        return f"{sub}/{orig_name}"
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
    """传一个资产到 release；同名先删（GitHub 不许覆盖）。"""
    rel = api_get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", token)
    name = path.name
    for a in rel["assets"]:
        if a["name"] == name:
            run(["curl", "-fsSL", "-X", "DELETE",
                 "-H", f"Authorization: Bearer {token}",
                 "-H", "Accept: application/vnd.github+json",
                 f"https://api.github.com/repos/{repo}/releases/assets/{a['id']}"])
            break
    with open(path, "rb") as f:
        data = f.read()
    url = (f"https://uploads.github.com/repos/{repo}/releases/{rel['id']}/assets"
           f"?name={name}")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/octet-stream")
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def delete_asset(repo, tag, name, token):
    """删掉 release 里的某个资产（同名不留两份）。"""
    rel = api_get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", token)
    for a in rel["assets"]:
        if a["name"] == name:
            run(["curl", "-fsSL", "-X", "DELETE",
                 "-H", f"Authorization: Bearer {token}",
                 "-H", "Accept: application/vnd.github+json",
                 f"https://api.github.com/repos/{repo}/releases/assets/{a['id']}"])
            return True
    return False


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

    # 跨 org 上传要 App 令牌（每个工厂仓一个）
    tokens = {}

    def token_for(repo):
        if repo not in tokens:
            if not args.app_token_cmd:
                raise SystemExit("要传回别的 org ⇒ 得给 --app-token-cmd")
            # 命令要拆成 argv（一个字符串会被当成程序名 ⇒ FileNotFoundError）
            tokens[repo] = run(args.app_token_cmd.split() + [repo]).strip()
        return tokens[repo]

    # 已签记录：包 → 版本 → {fingerprint, url, assets}
    # ⇒ 指纹没变就**跳过**（签名带时间戳 ⇒ 重签字节就变 ⇒ 资产被替换 ⇒ 缓存乱）
    state_path = pathlib.Path(args.state)
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    section = args.section or args.format
    signed_state = state.get(section, {})

    mapping = {}
    for pkg, p in facts.get("packages", {}).items():
        build_repo = p.get("build_repo")
        for rel in p.get("releases", []):
            tag = rel.get("tag")
            version = str(rel.get("version"))
            fp = rel.get("fingerprint", "")
            done = signed_state.get(pkg, {}).get(version)
            if done and done.get("fingerprint") == fp:
                # 指纹没变 ⇒ 已经签过 ⇒ 不重签（重签字节会变 ⇒ 资产被替换 ⇒ 缓存乱）
                print(f"跳过 {pkg} {version}（指纹没变，已签过）")
                for orig, url in (done.get("assets") or {}).items():
                    mapping[orig] = url
                continue
            for asset in rel.get("assets", []):
                if asset.get("format") != args.format:
                    continue
                fn = asset["file"]
                url = asset["download"]
                dest = stage / fn
                want = asset.get("sha256")
                want_size = asset.get("size")
                for attempt in (1, 2):
                    if not dest.exists():
                        print(f"取 {pkg} {rel['version']} {fn}")
                        with urllib.request.urlopen(url, timeout=300) as r, open(dest, "wb") as f:
                            f.write(r.read())
                    # 大小先对（截断的下载是最常见的错），再对 sha256
                    if want_size and dest.stat().st_size != want_size:
                        print(f"  大小不符，重下：{fn}")
                        dest.unlink()
                        continue
                    if want and sha256_file(dest) != want:
                        print(f"  sha256 不符，重下：{fn}")
                        dest.unlink()
                        continue
                    break
                else:
                    raise SystemExit(f"取不到 {fn}（大小或 sha256 一直对不上）")

                out_url = url
                out_name = fn
                sig_url = None
                if args.sign == "rpm":
                    # rpm 的签名**在包里面** ⇒ 另存一份签好的，包名带标记
                    keyuid = os.environ.get("SIGN_KEYUID", "")
                    if not keyuid:
                        raise SystemExit("要签 rpm ⇒ 得给 SIGN_KEYUID（钥匙的 uid）")
                    out_name = fn.rsplit(".", 1)[0] + ".x-cmd-signed." + fn.rsplit(".", 1)[1]
                    signed = stage / out_name
                    run(["rpm", "--define", "_signature gpg", "--define", f"_gpg_name {keyuid}",
                         "--define", "__gpg /usr/bin/gpg", "--define", "_gpg_path " + os.environ.get("GNUPGHOME", ""),
                         "--addsign", str(dest)])
                    signed.write_bytes(dest.read_bytes())
                    print(f"传 {pkg} {out_name} → {build_repo}")
                    res = upload(build_repo, tag, signed, token_for(build_repo))
                    out_url = res["browser_download_url"]
                elif args.sign == "gpg":
                    # 分离签名（pacman）：**包本身不签名**，签名是 <包名>.sig
                    sig = stage / (fn + ".sig")
                    run(["gpg", "--batch", "--yes", "-u", os.environ.get("SIGN_FPR", ""),
                         "--detach-sign", "-o", str(sig), str(dest)])
                    print(f"传 {pkg} {sig.name} → {build_repo}")
                    res = upload(build_repo, tag, sig, token_for(build_repo))
                    sig_url = res["browser_download_url"]

                # 协议路径用**签好后的名字**（out_name）：
                #   路径的最后一段 = release 里的资产名 ⇒ 一一对应，不是两套名字
                a2 = dict(asset)
                a2["version"] = rel.get("version")
                path_key = protocol_path(args.format, pkg, a2, out_name)
                mapping[path_key] = out_url
                if sig_url:
                    # 客户端按 <包名>.sig 找签名 ⇒ 那一项也得能取到
                    mapping[path_key + ".sig"] = sig_url

    out = pathlib.Path(args.out)
    doc = json.loads(out.read_text()) if out.exists() else {}
    # 合并（历史条目留着）但**只留本生态格式的键**
    # ⇒ 别的生态的条目不会混进来（同一个工厂 release 里有各生态的资产）
    keep = {
        "deb": (".deb",),
        "rpm": (".rpm",),
        "apk": (".apk",),
        "pacman": (".pkg.tar.zst", ".pkg.tar.zst.sig"),
        "conda": (".conda",),
    }[args.format]
    old_map = {k: v for k, v in doc.get(section, {}).items() if k.endswith(keep)}
    old_map.update(mapping)
    doc[section] = dict(sorted(old_map.items()))
    out.write_text(json.dumps(doc, indent=2) + "\n")

    # 写已签记录（下次跑：指纹没变的就跳过）
    for pkg, p in facts.get("packages", {}).items():
        for rel in p.get("releases", []):
            version = str(rel.get("version"))
            fp = rel.get("fingerprint", "")
            if not fp:
                continue
            urls = {k: v for k, v in mapping.items()
                    if k.endswith(".rpm") or k.endswith(".pkg.tar.zst") or k.endswith(".deb")
                    or k.endswith(".apk") or k.endswith(".conda")}
            if urls:
                signed_state.setdefault(pkg, {})[version] = {
                    "fingerprint": fp,
                    "assets": {k: v for k, v in mapping.items() if v in urls.values()},
                }
    state[section] = signed_state
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    print(f"已签记录 → {state_path}")
    print(f"映射 {len(mapping)} 条（{section}）")
    for k, v in sorted(mapping.items()):
        print("  ", k, "→", v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
