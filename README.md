# Retro Ubuntu App Store

Ubuntu 10.04 (Lucid Lynx) came out in 2010. Its package servers have moved away, and
most websites refuse its Firefox. This project brings both back: an app store you run
yourself, and [Retro Web](#browsing-https-websites-on-1004), which opens today's HTTPS
websites in Firefox 3.6. Retro Web also works without the store:
**[download it here](https://github.com/NumberizeGaming/retro-store/releases)**.

![LBreakout2, installed from the store, running on Ubuntu 10.04](docs/real-10.04-desktop.png)

It has five parts:

1. **Repository**: a partial mirror of Lucid plus your own packages, signed with your key.
2. **Storefront**: a website that works in Firefox 3.6, with ratings and Install buttons.
3. **Client package**: connects a 10.04 computer and installs with one click.
4. **Build environment**: Ubuntu 10.04 in Docker, for compiling today's software for it.
5. **Retro Web**: TLS 1.3 and today's root certificates for the old Firefox.

8.04, 12.04 and 14.04 are prepared in the configuration, but only 10.04 is tested.

## How it fits together

```
old-releases.ubuntu.com          your own .deb files
        | mirror.sh                      | add-deb.sh (checks them first)
        v                                v
   reprepro  ->  /srv/retro-store/www/ubuntu   (signed dists/ and pool/)
                        |                |
         nginx: HTTP and HTTPS       storefront reads Packages.gz
                        |                |
               apt on Ubuntu 10.04    Firefox 3.6 to today's browsers
```

The storefront has no package database. It re-reads the index whenever `Release`
changes, so publishing a package is all it takes to list it.

| Path | What it is |
| --- | --- |
| `install-server.sh` | Sets up a Debian 12+ or Ubuntu 22.04+ server |
| `repo/conf/` | reprepro configuration |
| `repo/seeds/lucid.list` | The packages to mirror; dependencies are added for you |
| `scripts/` | Key creation, mirroring, adding packages, verification |
| `nginx/`, `systemd/` | Web server and service files |
| `storefront/` | The Flask app, templates, artwork and curated app details |
| `client/` | Source of `retro-store-client.deb`, built on the server |
| `build/` | Ubuntu 10.04 in Docker and the recipes for packages built in it |
| `tests/` | Storefront tests |

## Install

You need a server or VM with Debian 12+ or Ubuntu 22.04+. As root:

```sh
git clone https://github.com/NumberizeGaming/retro-store.git
cd retro-store
./install-server.sh                      # first run only creates the config
nano /etc/retro-store/config.env         # set RETRO_HOST
./install-server.sh
/opt/retro-store/scripts/mirror.sh --dry-run lucid   # shows the download size
/opt/retro-store/scripts/mirror.sh lucid
/opt/retro-store/client/build-client.sh              # builds and publishes the client package
```

The seed list as shipped is 57 packages, which becomes 723 with dependencies,
about 900 MB for i386 and amd64 together.

### Going live

The installer creates a self-signed certificate so nginx can start. Replace it:

```sh
apt-get install certbot
certbot certonly --webroot -w /srv/retro-store/acme -d YOUR_HOST --deploy-hook \
  'cp -L $RENEWED_LINEAGE/fullchain.pem $RENEWED_LINEAGE/privkey.pem /etc/retro-store/tls/ && systemctl reload nginx'
```

Never add an HTTP to HTTPS redirect or an HSTS header, on this server or on a
proxy or CDN in front of it. Either one locks 10.04 out.

**Back up `/srv/retro-store/gnupg` somewhere offline.** The signing key has no
passphrase, because signing is unattended. If it is lost, every client has to be
given a new key by hand.

## Everyday tasks

```sh
cd /opt/retro-store/scripts
./add-deb.sh lucid /tmp/mygame_1.0-1~lucid1_i386.deb    # publish your own package
./mirror.sh lucid                                       # after editing repo/seeds/lucid.list
./verify-repo.sh lucid http://YOUR_HOST/ubuntu          # check it as an old client sees it
```

`add-deb.sh` refuses packages that 10.04 could not use: xz or zstd compression
(its dpkg reads neither) and binaries that need a glibc newer than 2.11 or a
libstdc++ newer than GCC 4.4's.

Give each release its own version suffix (`~lucid1`, `~precise1`). All releases
share one pool, so two different files cannot have the same name.

To remove a package:

```sh
runuser -u retrorepo -- env HOME=/srv/retro-store reprepro -b /srv/retro-store/repo remove lucid NAME
```

### App details, icons and screenshots

Names, categories and icons come from Ubuntu's own `app-install-data` package when
it is mirrored (it is in the seed list). To override or add to them:

- **In your own .deb**, add control fields: `Retro-Name`, `Retro-Category`,
  `Retro-Summary`, `Retro-Note`.
- **For any package**, add `storefront/metadata/NAME.json` with `name`,
  `summary`, `category` and `note`.
- **Icon**: `storefront/media/icons/NAME.png`, 48x48.
- **Screenshots**: `storefront/media/screenshots/NAME/1.png`, `2.png` and so on.
  Use PNG, JPEG or GIF: Firefox 3.6 cannot show WebP.

Then run `install-server.sh` again, or edit under `/opt/retro-store` directly.

Categories: `retro-patches`, `accessories`, `education`, `games`, `graphics`,
`internet`, `office`, `programming`, `sound-video`, `system`.

### Hiding a review

```sh
cd /opt/retro-store/storefront
runuser -u retrostore -- python3 -m retrostore.reviews /srv/retro-store/data/reviews.db list
runuser -u retrostore -- python3 -m retrostore.reviews /srv/retro-store/data/reviews.db hide 12
```

## The client package

`client/build-client.sh` builds `retro-store-client_1.0_all.deb` with your server's
name and public key inside, and publishes it. The storefront then links to it from
"Set up this store". On the 10.04 computer: download it, open it, click Install.

An Install button then leads to this:

![Asking first, installing, and done](docs/client-install-steps.png)

| It does | Where |
| --- | --- |
| Adds your repository | `/etc/apt/sources.list.d/retro-store.list` |
| Comments out sources that no longer exist | `/etc/apt/sources.list`, marked `#retro-store#` |
| Trusts your key | `apt-key add` |
| Handles `apt://` links | GConf default for `/desktop/gnome/url-handlers/apt` |
| Asks, then installs through `gksu` with a progress bar | `/usr/bin/retro-store-install` |

Removing the package undoes all of it. Other sources, such as PPAs, are left alone.

An `apt://` link can come from any website, so the installer accepts exactly one
package name, always asks first, and never removes other packages. What it did is in
`/var/log/retro-store.log`.

After changing something in `client/`, run `build-client.sh 1.1` with a higher
version. The client is tested on 10.04 only. To offer it for another release, test it
there and then add the codename to `RETRO_CLIENT_RELEASES` in `config.env`.

## Building packages for 10.04

A program compiled on a current system fails on 10.04 with
`version 'GLIBC_2.34' not found`: it is linked against the C library of the system
that built it. The cure is to compile it **on 10.04**. `build/` does that in Docker,
on any PC, so it does not have to run on the server.

```sh
build/build-package.sh retro-curl          # .deb files for i386 and amd64 in build/out
```

| Recipe | What you get |
| --- | --- |
| `retro-curl` | curl 8.24 with OpenSSL 3.5 built in, so 10.04 can use TLS 1.3 |
| `ca-certificates-retro` | Mozilla's current root certificates, next to the old ones |
| `retro-web` | Opens HTTPS websites in Firefox 3.6 through a local proxy |
| `zstd` | Opens `.zst` archives; also the example to copy for your own recipe |

Copy the results to the server and publish them. They then show up in the store, and
as optional extras on the setup page:

```sh
/opt/retro-store/scripts/add-deb.sh lucid /tmp/*~lucid1_*.deb
```

### Your own package

A recipe is a folder with three files. Copy `build/recipes/zstd` and change it. This
is all of it:

`recipe.sh` says what to build and from which files:

```sh
# The simplest recipe here: start from this one for your own packages.
NAME=zstd
VERSION=1.5.7-1~lucid1
ARCHES="i386 amd64"
SMOKE="usr/bin/zstd --version"     # a command that must succeed afterwards
# The address and SHA-256 of everything the build needs, one per line.
SOURCES="
https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3
"
```

`build.sh` compiles it inside Ubuntu 10.04 and puts the files in `$ROOT`:

```sh
# Runs inside Ubuntu 10.04. $CC is its compiler, set up for the right architecture.
. /work/lib.sh
tar -xzf "$SRC"/zstd-*.tar.gz
cd zstd-*/

# Before glibc 2.17, clock_gettime() was in a library of its own, librt.
export LDFLAGS="-lrt"
# Without the optional libraries, so that the package needs only glibc.
make -C programs zstd-release -j"$JOBS" HAVE_ZLIB=0 HAVE_LZMA=0 HAVE_LZ4=0

install -D -m 755 programs/zstd "$ROOT/usr/bin/zstd"
ln -s zstd "$ROOT/usr/bin/unzstd"
ln -s zstd "$ROOT/usr/bin/zstdcat"
install -D -m 644 programs/zstd.1 "$ROOT/usr/share/man/man1/zstd.1"
gzip -9n "$ROOT/usr/share/man/man1/zstd.1"
install -D -m 644 LICENSE "$ROOT/usr/share/doc/$NAME/copyright"
make_deb
```

`control` describes the package. Name, version and architecture are filled in:

```
Maintainer: Retro Ubuntu App Store <archive@retro.example.org>
Section: utils
Priority: optional
Depends: libc6 (>= 2.11)
Homepage: https://facebook.github.io/zstd/
Retro-Name: Zstandard
Retro-Category: retro-patches
Retro-Summary: Open .zst archives, which many projects use today
Description: fast compression program for .zst files
 Zstandard is newer than this Ubuntu release, which therefore cannot open .zst
 files on its own.
 .
  zstdcat archive.tar.zst | tar -x
```

If compiling needs Lucid packages that are not in the image, list them in `recipe.sh`,
for example `BUILD_DEPS="libncurses5-dev"`.

`build-package.sh` downloads the sources and checks their SHA-256, compiles without
any network access, checks that no binary needs a newer glibc than 10.04 has, and
runs the smoke test.

Tips for old compilers and libraries:

- GCC is 4.4: C99 works, C11 and C++11 mostly do not.
- `undefined reference to 'clock_gettime'` means the link needs `-lrt`. Functions that
  moved into the main C library since then need `-lrt`, `-ldl` or `-lpthread` here.
- If a program needs a newer library than Lucid has, build that library in the same
  recipe and link it statically. `retro-curl` does this with OpenSSL.
- For a look around: `docker run --rm -it retro-lucid-build` is a shell in 10.04.

### Why the build system is 32-bit

64-bit programs from 2010 call an old kernel interface (vsyscall) that many current
kernels, including the one in WSL 2 and Docker Desktop, have switched off. There, a
64-bit Lucid program crashes as soon as it asks for the time. 32-bit programs are not
affected, and Lucid's 32-bit compiler builds 64-bit programs with `gcc -m64`.

## Browsing HTTPS websites on 10.04

Firefox 3.6 stops at TLS 1.0. `retro-web` adds **Applications > Internet > Retro
Web**: a separate Firefox window whose pages are fetched by `retro-curl`.

```
Firefox 3.6 --http, inside the computer--> proxy --TLS 1.3, certificate checked--> website
```

![Today's Wikipedia in Firefox 3.6 on Ubuntu 10.04](docs/retro-web-wikipedia.png)

- Type addresses without `https://`. With it, Firefox tries to do the encryption itself
  and shows "The proxy server is refusing connections". Links work either way.
- An address that was linked with `https://` is only ever fetched over HTTPS with a
  valid certificate. An `http://` address uses HTTPS when the website offers it.
- Firefox shows no padlock, so people cannot tell a genuine page from a fake one.
  **It is for reading, not for passwords.**
- It fixes the connection, not the browser: websites built on modern JavaScript still
  look broken.
- Big pages need patience, because every picture gets its own connection. In a virtual
  machine with one processor, a long Wikipedia article took 30 to 40 seconds to appear.
- The store itself does not need it. It works over plain HTTP.

**Only want Retro Web?** You do not need a store for it. [Download it](https://github.com/NumberizeGaming/retro-store/releases)
and follow the steps there.

Or build the three packages yourself on a PC with Docker (use `amd64` for a 64-bit 10.04):

```sh
build/build-package.sh ca-certificates-retro
build/build-package.sh retro-curl i386
build/build-package.sh retro-web
```

Copy them from `build/out` to the 10.04 computer, for example on a USB stick, and
install them there:

```sh
sudo dpkg -i ca-certificates-retro_*.deb retro-curl_*.deb retro-web_*.deb
```

## Adding another Ubuntu release

8.04, 12.04 and 14.04 are already in the reprepro configuration. Fill in the seed
list, then:

```sh
/opt/retro-store/scripts/init-repo.sh precise
/opt/retro-store/scripts/mirror.sh precise
```

A release switcher appears in the storefront once more than one is published.

## Compatibility decisions

| Decision | Why |
| --- | --- |
| RSA 4096 key, v4 | gpg 1.4.10 predates Ed25519 and newer key formats |
| SHA-256 signatures, not SHA-1 | gpg 1.4.10 verifies SHA-256, so SHA-1 is unnecessary |
| Separate `Release.gpg` | Lucid's apt predates `InRelease` |
| Only `.gz` and `.bz2` indexes | Lucid's apt cannot read `.xz` or `.zst` |
| No `Valid-Until` | Old machines often have a dead clock battery |
| Repository over plain HTTP | OpenSSL 0.9.8 has no TLS 1.2; the GPG signature protects packages |

## The Install Now button

A stock 10.04 desktop already understands `apt://` links: Firefox passes them to
`apturl`, which asks for confirmation and installs. So once a computer has this
repository and its key, the button works even without the client package.
Firefox asks which application to use the first time; choose `apturl`, or
`retro-store-install` when the client package is installed.
Screenshots: [the click in Firefox 3.6](docs/firefox-3.6-install-click.png),
[apturl's question](docs/lucid-apturl-dialog.png).

## Trying it in VirtualBox

A VM can use a store that runs on the same PC. VirtualBox calls the PC `10.0.2.2`, so
set `RETRO_HOST=10.0.2.2` in `config.env`. Then allow the connection once, while the
VM is switched off:

```sh
VBoxManage modifyvm "NAME OF THE VM" --nat-localhostreachable1 on
```

In the VM, open `http://10.0.2.2/`.

## Known limits

- **First contact is trust on first use.** 10.04 fetches the key over HTTP. The
  setup page shows the fingerprint so people can compare it on another device.
- **This does not make 10.04 secure.** Mirrored packages stop at April 2015.
- **It is a partial mirror.** Packages outside the seed list and its dependencies
  are not available to clients.
- **Source code.** Copyleft licences such as the GPL expect you to offer source for
  binaries you distribute. `add-deb.sh` also accepts `.dsc` files for this.
- **Ratings are light on protection**: one review per address and app, a rate limit
  and a hidden field for bots.

## Tests

```sh
apt-get install python3-pytest python3-flask
python3 -m pytest tests
```

These cover the storefront. The client, Retro Web and the packages were tested by hand
on 32-bit Ubuntu 10.04, including a real desktop in VirtualBox. On 64-bit 10.04, only
Retro Web was tried.

## Licence

The code here is under the [MIT licence](LICENSE). Packages that you mirror or build keep
their own licences.

This is an independent project, not affiliated with or endorsed by Canonical. Ubuntu is a
trademark of Canonical Ltd. The Wikipedia screenshot shows the article
[Ubuntu](https://en.wikipedia.org/wiki/Ubuntu), under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
