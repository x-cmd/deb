---
x-title: Install x-cmd via APT
x-desc: Add the official x-cmd APT repository on Debian or Ubuntu, install the x-cmd package, and verify with one command.
x-sidebar: Install
x-keywords: x-cmd, APT, Debian, Ubuntu, install, sources.list, trusted=yes
x-json-ld:
  '@context': https://schema.org
  '@graph':
    - '@type': TechArticle
      headline: 'Install x-cmd via APT'
      inLanguage: 'en'
      about: 'APT installation of x-cmd on Debian and Ubuntu'
---

# Install x-cmd via APT

> The official x-cmd APT repository, served at
> <https://www.x-cmd.com/deb/>. One-line install on any Debian or
> Ubuntu system — no GPG key required today (the repo is unsigned,
> hence `[trusted=yes]`).

This page walks you through adding the repository, refreshing
your package index, and installing `x-cmd`. The deep dives on
pages 1..3 explain how the `.deb` is built, how to verify the
package, and what the repo publishes in terms of metadata.

## Quick install

The fastest path — one command, no editor:

```sh
echo "deb [trusted=yes] https://www.x-cmd.com/deb/ stable main" \
  | sudo tee /etc/apt/sources.list.d/x-cmd.list
sudo apt update && sudo apt install -y x-cmd
```

Verify:

```sh
x --version
```

You should see a `0.9.9` (or newer) version string. Done.

## Step-by-step

If you'd rather see every step:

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

`x-cmd.list` is the canonical sources-list snippet that this
repo publishes alongside the packages. Piping it through
`install -m 0644` lands it at the standard APT location with
the right permissions.

## What you can install

This repository currently carries four packages:

| Package | Version | Architectures | What it does |
| --- | --- | --- | --- |
| `x-cmd` | 0.9.9 | all | x-cmd itself: a bootstrapper for 1000+ command line tools (a POSIX shell library) |
| `spinip` | 0.4.1 | amd64 / arm64 | Speed-pin the fastest edge IPs into `/etc/hosts` (a zero-daemon Zig CLI) |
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

## How to use it

### x-cmd (the toolkit)

Available in **new shells** right after installing:

```sh
x --version
x --help
```

To use it in the shell you are already in:

```sh
. ~/.x-cmd.root/X
```

After that `x <command>` reaches a thousand tools — e.g. `x gh`, `x jq`, `x curl`.

### spinip (pin the fastest IPs)

Zero daemon: it benchmarks the edge endpoints once and writes the fastest into
`/etc/hosts`.

```sh
spinip --version
spinip --help
```

⚠️ it **modifies `/etc/hosts`**, so it needs root; try a dry-run option first.

### token-actuary (token audit)

```sh
token-actuary --version
token-actuary --help
```

### zhhz (Chinese conversion)

```sh
zhhz --from cn-s --to cn-tw <<< '简体中文'   # → 簡體中文
zhhz --help
```

## What gets installed

| Item | Value |
| --- | --- |
| Package | `x-cmd` |
| Version | `0.9.9` (or newer) |
| Architecture | `all` (architecture-independent shell code) |
| Maintainer | Li Junhao <l@x-cmd.com> |
| Homepage | <https://www.x-cmd.com> |
| Filename | `pool/main/x/x-cmd/x-cmd_0.9.9_all.deb` |
| Size | ~4.16 MB |
| SHA-256 | `0e0e24f1d67bf69a3f748f8b1c75e091381292a81ebe87b4f2290859dc40a3a9` |

The package is `Architecture: all`, so the same artifact is
indexed once and served across every architecture APT knows about.

## Why `[trusted=yes]`

The repository is currently **unsigned** — there is no GPG key
under `etc/apt/trusted.gpg.d/` and the `Release` file carries no
`Signed-By` directive. This is a known gap (see
[Security](../2-security/en.md) for the plan to add an `InRelease`
signature once the key is published).

`[trusted=yes]` is APT's opt-in escape hatch for unsigned
repositories. It tells `apt` to skip the signature check for
this specific source. Drop the option — and add the key — once
signing is live.

## Verify the package manually

If you don't want to add the repo, you can also fetch and
install the `.deb` directly:

```sh
curl -fsSLO https://www.x-cmd.com/deb/pool/main/x/x-cmd/x-cmd_0.9.9_all.deb
echo "0e0e24f1d67bf69a3f748f8b1c75e091381292a81ebe87b4f2290859dc40a3a9  x-cmd_0.9.9_all.deb" | sha256sum -c -
sudo apt install ./x-cmd_0.9.9_all.deb
```

This works without modifying your sources.list at all — useful
on locked-down CI runners or ephemeral containers.

## Next steps

- Want to package your own `.deb` for distribution via APT?
  See [Packaging](../1-packaging/en.md).
- Want to understand what "unsigned" means in practice and
  what's coming? See [Security](../2-security/en.md).
- Curious about what the repo currently publishes (versions,
  checksums, architectures)? See [Stats](../3-stats/en.md).

Source: [`README.md`](../../README.md).
