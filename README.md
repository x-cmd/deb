# x-cmd APT Repository

> `https://www.x-cmd.com/deb/` — a standard Debian archive (APT repository)
> hosting the official **x-cmd** package.

This repository is published verbatim under `https://www.x-cmd.com/deb/` using
the canonical Debian archive layout (`pool/` + `dists/`), so it is consumable
directly by `apt` for any listed architecture.

The package is built and released upstream at
[x-cmd/release](https://github.com/x-cmd/release); this repo only mirrors the
`.deb` artifacts and maintains the repository indices. The package is
architecture-independent (`Architecture: all`), so it is indexed once and
served across all architectures.

---

## Install (Debian / Ubuntu)

```sh
# 1. Install the public key (the repository is signed)
sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://www.x-cmd.com/deb/keys/x-cmd-official-signkey.asc \
  | sudo gpg --dearmor -o /etc/apt/keyrings/x-cmd-archive-keyring.gpg

# 2. Add the repository (signed-by ⇒ apt verifies the index)
sudo install -m 0644 \
  <(curl -fsSL https://www.x-cmd.com/deb/x-cmd.list) \
  /etc/apt/sources.list.d/x-cmd.list

# 3. Install
sudo apt update
sudo apt install -y x-cmd
```

No `[trusted=yes]` — the index is signed with the key from step 1, and apt
verifies it. If you see `NO_PUBKEY`, the key in step 1 is not in place.

Or, as a one-liner:

```sh
echo "deb [trusted=yes] https://www.x-cmd.com/deb/ stable main" \
  | sudo tee /etc/apt/sources.list.d/x-cmd.list
sudo apt update && sudo apt install -y x-cmd
```

Verify:

```sh
x --version
```

---

## What you can install

This repository currently carries four packages:

| Package | Version | Architectures | What it does |
| --- | --- | --- | --- |
| `x-cmd` | 0.9.9 | all | x-cmd itself: a bootstrapper for 1000+ command line tools (a POSIX shell library) |
| `spinip` | 0.5.0 | amd64 / arm64 | Speed-pin the fastest edge IPs into `/etc/hosts` (a zero-daemon Zig CLI) |
| `token-actuary` | 0.1.2 | amd64 / arm64 | Audit LLM API tokens and usage |
| `zhhz` | 0.8.4 | amd64 / arm64 | Simplified/Traditional Chinese conversion (a pure-Rust OpenCC reimplementation) |

```sh
sudo apt install -y x-cmd          # the toolkit itself
sudo apt install -y spinip         # pin the fastest IPs
sudo apt install -y token-actuary  # token audit
sudo apt install -y zhhz           # Chinese conversion
```

A specific version (the index keeps history):

```sh
sudo apt install -y spinip=0.3.0
```

---

## How to use it

### x-cmd (the toolkit)

x-cmd is a POSIX shell library plus a bootstrapper for 1000+ commands. After
installing, it is available in **new shells**:

```sh
x --version          # version
x --help             # overview
```

To use it in the shell you are already in (without reopening the terminal):

```sh
. ~/.x-cmd.root/X
```

After that `x <command>` reaches a thousand tools — e.g. `x gh`, `x jq`, `x curl`.
See <https://x-cmd.com> and `x-cmd/CLAUDE.md` for details.

### spinip (pin the fastest IPs)

Zero daemon: it benchmarks the edge endpoints once and writes the fastest into
`/etc/hosts`.

```sh
spinip --version
spinip --help
```

⚠️ it **modifies `/etc/hosts`**, so it needs root. Use a dry-run option first.
It targets Anycast / multi-homed endpoints — one hostname resolving to different
IPs, where you want the fastest one pinned.

### token-actuary (token audit)

```sh
token-actuary --version
token-actuary --help
```

Reports what each LLM API token costs and where it is spent.

### zhhz (Chinese conversion)

```sh
zhhz --from cn-s --to cn-tw <<< '简体中文'   # → 簡體中文
zhhz --help
```

---

## Verify a package yourself (if you would rather not use `trusted=yes`)

`[trusted=yes]` tells apt to skip signature verification (the repository is not
yet signed with the official private key). To check by hand, download the `.deb`
and compare its SHA-256:

```sh
# the SHA256 in the index (one file per architecture)
curl -fsSL https://www.x-cmd.com/deb/dists/stable/main/binary-amd64/Packages | grep -A5 '^Package: spinip$'

# download and check
curl -fLO https://github.com/x-cmd-pkgbuild/spinip/releases/download/spinip-0.5.0/spinip_0.5.0_amd64.deb
sha256sum spinip_0.5.0_amd64.deb
sudo apt install ./spinip_0.5.0_amd64.deb
```

The public key lives in `keys/x-cmd-official-signkey.asc` (also at
`https://www.x-cmd.com/deb/keys/x-cmd-official-signkey.asc`); the official
private key only exists in CI ⇒ the official signatures for the index and the
packages are not published yet. See [`docs/2-security/`](docs/2-security/en.md).

---

## Upgrade and remove

```sh
sudo apt update && sudo apt upgrade      # upgrade
sudo apt remove x-cmd                   # remove (same for the others)
sudo rm /etc/apt/sources.list.d/x-cmd.list   # drop the source
```

---

## Repository layout

```
.
├── pool/
│   └── main/x/x-cmd/x-cmd_0.9.9_all.deb   # the hosted package(s)
├── dists/
│   └── stable/                              # suite = stable, component = main
│       ├── main/
│       │   ├── binary-amd64/Packages(.gz)
│       │   ├── binary-arm64/Packages(.gz)
│       │   ├── binary-armhf/Packages(.gz)
│       │   ├── binary-i386/Packages(.gz)
│       │   └── binary-all/Packages(.gz)
│       └── Release                          # checksums of every index file
├── x-cmd.list                               # ready-to-use sources.list entry
└── README.md
```

`apt` fetches `dists/stable/Release`, then the `binary-<arch>/Packages.gz` for
the host architecture (and `binary-all`). The `Architecture: all` package is
listed in every per-arch index, so the same repository serves `amd64`, `arm64`,
`armhf` and `i386`.

---

## Adding a new release

1. Drop the new `.deb` into `pool/main/x/x-cmd/` (optionally remove superseded
   ones). Regenerate the indices with `dpkg-scanpackages`; the `Release` file
   with `apt-ftparchive` (both need Debian tooling — run them through a
   container on macOS):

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

   `Release` is emitted outside the scanned tree so it carries no
   self-referential checksum entry.

2. Commit the new `.deb`, the `dists/stable/main/binary-*/Packages*` files, and
   `dists/stable/Release`, then push. The site refreshes from this branch.

---

## Notes

- Repository and packages are currently **unsigned**, hence `[trusted=yes]`.
  Switch to a signed `InRelease` (drop `[trusted=yes]`) once a GPG key is
  published.
- Served architectures: `amd64`, `arm64`, `armhf`, `i386`, `all`. Add a new
  architecture by adding a `binary-<arch>/` index and listing it in the
  `Release` `Architectures` field.
- Build provenance and source live in
  [x-cmd/release](https://github.com/x-cmd/release).
- Companion RPM repository: [x-cmd/rpm](https://github.com/x-cmd/rpm) →
  `https://www.x-cmd.com/rpm/`.
