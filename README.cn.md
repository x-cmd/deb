# x-cmd APT 仓库

> `https://www.x-cmd.com/deb/` —— 一个标准 Debian 归档（APT
> 仓库），托管官方 **x-cmd** 包。

本仓库按 Debian 标准布局（`pool/` + `dists/`）原样发布到
`https://www.x-cmd.com/deb/`，所以对任何已列出的架构都能
被 `apt` 直接消费。

包由上游
[x-cmd/release](https://github.com/x-cmd/release) 构建并发布；
本仓库只镜像 `.deb` 产物并维护仓库索引。包是架构无关的
（`Architecture: all`），所以一次索引，所有架构都受益。

---

## 安装（Debian / Ubuntu）

```sh
# 1. 添加仓库（目前未签名 → [trusted=yes]）
sudo install -m 0644 \
  <(curl -fsSL https://www.x-cmd.com/deb/x-cmd.list) \
  /etc/apt/sources.list.d/x-cmd.list

# 2. 安装 x-cmd
sudo apt update
sudo apt install -y x-cmd
```

一行版本：

```sh
echo "deb [trusted=yes] https://www.x-cmd.com/deb/ stable main" \
  | sudo tee /etc/apt/sources.list.d/x-cmd.list
sudo apt update && sudo apt install -y x-cmd
```

验证：

```sh
x --version
```

---

## 能装什么

这个仓现在有四个包：

| 包 | 版本 | 架构 | 干什么 |
| --- | --- | --- | --- |
| `x-cmd` | 0.9.9 | all | x-cmd 本体：一千多个命令行工具的引导器（POSIX shell 库） |
| `spinip` | 0.5.0 | amd64 / arm64 | 把最快的边缘 IP 钉进 `/etc/hosts`（零守护进程的 Zig CLI） |
| `token-actuary` | 0.1.2 | amd64 / arm64 | 审计 LLM API 的 token 与用量 |
| `zhhz` | 0.8.4 | amd64 / arm64 | 简繁转换（纯 Rust 重写的 OpenCC） |

```sh
sudo apt install -y x-cmd          # 本体
sudo apt install -y spinip         # 钉 IP
sudo apt install -y token-actuary  # token 审计
sudo apt install -y zhhz           # 简繁转换
```

装指定版本（索引里留了历史版本）：

```sh
sudo apt install -y spinip=0.3.0
```

---

## 怎么用

### x-cmd（本体）

`x-cmd` 是一套 POSIX shell 库 + 上千个命令的引导器。装完在**新开的 shell** 里可用：

```sh
x --version          # 看版本
x --help             # 总览
```

要在当前 shell 里立刻用（不重开终端）：

```sh
. ~/.x-cmd.root/X
```

然后 `x <命令>` 就能调用上千个工具，比如 `x gh`、`x jq`、`x curl`。
细节见 <https://x-cmd.com> 与 `x-cmd/CLAUDE.md`。

### spinip（钉 IP）

零守护进程：跑一次，测出各边缘节点的速度，把最快的写进 `/etc/hosts`。

```sh
spinip --version
spinip --help
```

⚠️ 它会**改 `/etc/hosts`**，需要 root 权限；用完可以用 `--dry-run` 之类选项先看。
它面向 Anycast / 多归属端点的场景 —— 同一个域名解析到不同 IP，用它把最快的那个钉住。

### token-actuary（token 审计）

```sh
token-actuary --version
token-actuary --help
```

用来盘 LLM API 的 token 花费与去向。

### zhhz（简繁转换）

```sh
zhhz --from cn-s --to cn-tw <<< '简体中文'   # → 簡體中文
zhhz --help
```

---

## 自己核对包（不想 trusted=yes 时）

`[trusted=yes]` 让 apt 跳过签名校验（仓库目前未用官方私钥签名）。
想自己核对，就下 `.deb` 后比 SHA-256：

```sh
# 索引里的 SHA256（每个架构一份）
curl -fsSL https://www.x-cmd.com/deb/dists/stable/main/binary-amd64/Packages | grep -A5 '^Package: spinip$'

# 下包并核对
curl -fLO https://github.com/x-cmd-pkgbuild/spinip/releases/download/spinip-0.5.0/spinip_0.5.0_amd64.deb
sha256sum spinip_0.5.0_amd64.deb
sudo apt install ./spinip_0.5.0_amd64.deb
```

公钥在 `keys/x-cmd-official-signkey.asc`（也能从
`https://www.x-cmd.com/deb/keys/x-cmd-official-signkey.asc` 取），
官方私钥只在 CI 里 ⇒ 索引与包的官方签名还没上线，见
[`docs/2-security/`](docs/2-security/cn.md)。

---

## 升级与卸载

```sh
sudo apt update && sudo apt upgrade      # 升级
sudo apt remove x-cmd                   # 卸载（其它包同理）
sudo rm /etc/apt/sources.list.d/x-cmd.list   # 不想用了就删源
```

---

## 仓库布局

```
.
├── pool/
│   └── main/x/x-cmd/x-cmd_0.9.9_all.deb   # 托管的包
├── dists/
│   └── stable/                              # suite = stable, component = main
│       ├── main/
│       │   ├── binary-amd64/Packages(.gz)
│       │   ├── binary-arm64/Packages(.gz)
│       │   ├── binary-armhf/Packages(.gz)
│       │   ├── binary-i386/Packages(.gz)
│       │   └── binary-all/Packages(.gz)
│       └── Release                          # 每个索引文件的 checksum
├── x-cmd.list                               # 开箱即用的 sources.list 片段
├── README.md                                # 英文 README
├── README.cn.md                             # 本文件
└── docs/                                    # 双语文档，每个主题一个目录
    ├── 0-install/    # en.md, cn.md, llms.md, faq.yml
    ├── 1-packaging/
    ├── 2-security/
    └── 3-stats/
```

`apt` 先拉 `dists/stable/Release`，再拉匹配本机架构（外加
`binary-all`）的 `Packages.gz`。`Architecture: all` 的包在
每个 per-arch 索引里都列出来，所以同一个仓库给 `amd64`、
`arm64`、`armhf`、`i386` 都用。

---

## 新版本发布

1. 把新的 `.deb` 放进 `pool/main/x/x-cmd/`（可选地删掉
   过期的）。用 `dpkg-scanpackages` 重建索引；用
   `apt-ftparchive` 重建 `Release`（这两个工具都是 Debian
   自带的——macOS 上跑容器）：

   ```sh
   docker run --rm -v "$PWD:/repo" debian:latest bash -lc '
     export DEBIAN_FRONTEND=noninteractive
     apt-get update -qq
     apt-get install -y -qq --no-install-recommends dpkg-dev apt-utils >/dev/null
     cd /repo
     for a in amd64 arm64 armhf i386 all; do
       out="dists/stable/main/binary-$a"; mkdir -p "$out"
       dpkg-scanpackages --multiversion --arch "$a" pool /dev/null > "$out/Packages"
       gzip -9c "$out/Packages" > "$out/Packages.gz"
     done
     rm -f dists/stable/Release
     apt-ftparchive release \
       -o APT::FTPArchive::Release::Origin=x-cmd \
       -o APT::FTPArchive::Release::Label=x-cmd \
       -o APT::FTPArchive::Release::Suite=stable \
       -o APT::FTPArchive::Release::Codename=stable \
       -o APT::FTPArchive::Release::Architectures="amd64 arm64 armhf i386 all" \
       -o APT::FTPArchive::Release::Components=main \
       -o APT::FTPArchive::Release::Description="x-cmd APT repository" \
       dists/stable > /tmp/Release && cp /tmp/Release dists/stable/Release'
   ```

   `Release` 在扫描树外生成，避免带自指的 checksum 条目。

2. 提交新的 `.deb`、`dists/stable/main/binary-*/Packages*`、
   `dists/stable/Release`，push。网站每天从本分支刷新一次。

---

## 说明

- 仓库和包目前**未签名**，所以要 `[trusted=yes]`。等 GPG
  key 发布后，切换成签过名的 `InRelease`（去掉 `[trusted=yes]`）。
- 支持的架构：`amd64`、`arm64`、`armhf`、`i386`、`all`。
  加新架构：新建 `binary-<arch>/` 索引，在 `Release` 的
  `Architectures` 一节加上。
- 构建出处和源码在
  [x-cmd/release](https://github.com/x-cmd/release)。
- 配套 RPM 仓库：[x-cmd/rpm](https://github.com/x-cmd/rpm) →
  `https://www.x-cmd.com/rpm/`。

---

## 文档站

用户文档在 `docs/`，每个主题一个目录，内含 en.md / cn.md / llms.md / faq.yml
四件套（目录名携带主题编号），结构对齐
[x-cmd/cve](https://github.com/x-cmd/cve)：

| 页面 | 内容 |
| --- | --- |
| [`docs/0-install/`](docs/0-install/cn.md) | 怎么装：sources.list、`apt install`、手动 `.deb` 校验 |
| [`docs/1-packaging/`](docs/1-packaging/cn.md) | 怎么自己打包 + 托管 APT 仓库 |
| [`docs/2-security/`](docs/2-security/cn.md) | `[trusted=yes]` 真相 + 签名计划 |
| [`docs/3-stats/`](docs/3-stats/cn.md) | 仓库对外发布什么（版本、大小、checksum） |
