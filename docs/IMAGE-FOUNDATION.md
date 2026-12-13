# Development image foundation

| Document control | Value |
| --- | --- |
| Authority | GoreeCloud project maintainer |
| Status | Development recipe; build and boot unverified |
| Internal document revision | rev.1 |
| External edition | 0.1 (development) |
| Last edited | 2026-12-13T19:12:23+00:00 |
| Canonical location | GoreeCloud/desktop-os/docs/IMAGE-FOUNDATION.md |

I define an AMD64 Debian trixie writable development disk recipe with KDE Plasma, KWin Wayland, SDDM, PipeWire, NetworkManager and Flatpak. The config follows mkosi 26-era syntax; see https://manpages.debian.org/trixie/mkosi/mkosi.1.en.html and https://packages.debian.org/trixie/kde-plasma-desktop . It is intentionally unsigned, not the future A/B verified system. No pinned package snapshot, reproducible artifact, image build, login session, Secure Boot or Horizon implementation is claimed.

## Safe validation
Run python3 tools/image_preflight.py check and python3 -m unittest discover -s tests -v. Stage using python3 tools/image_preflight.py stage. A stage is a new private copy with a content receipt, not a disk image. Root locked, no autologin or preset user, SSH and selected network services masked; no account credentials. The marker only indicates the boot unit ran, not integrity or graphical readiness. Full login needs separately designed local account provisioning. Verify actual unit/package behavior in a disposable offline guest. Never boot on production disks.

## Build admission
Use a dedicated qualified Debian-compatible mkosi 26 build environment with verified toolchain, disposable storage and QEMU/OVMF, package snapshot and provenance. Verify mkosi configuration parsing, package resolution, image checksum, disk partitioning and isolated boot with no NIC or host shared folders. No privileged installation or commands executed by the staging tool. No user session or desktop test until unique non-root enrollment is available.
