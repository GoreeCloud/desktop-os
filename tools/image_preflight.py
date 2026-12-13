#!/usr/bin/env python3
"""Validate the bounded development recipe and stage a fresh private copy.
No image build, host mutation, privilege escalation or network access.
"""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "images/personal"
MASKS = ("ssh.service", "ssh.socket", "sshd.service", "sshd.socket",
         "avahi-daemon.service", "avahi-daemon.socket", "cups.service",
         "cups.socket", "cups.path", "smbd.service", "nmbd.service",
         "nfs-server.service", "docker.service", "docker.socket")
UNIT_DIR = "mkosi.extra/etc/systemd/system/"
LINKS = {UNIT_DIR + name: "/dev/null" for name in MASKS}
LINKS[UNIT_DIR + "default.target"] = "/usr/lib/systemd/system/graphical.target"
LINKS[UNIT_DIR + "multi-user.target.wants/gc-desktop-boot-evidence.service"] = (
    "/usr/lib/systemd/system/gc-desktop-boot-evidence.service")
REGULAR = {"mkosi.conf",
           "mkosi.extra/usr/lib/goreecloud-desktop-os/release",
           "mkosi.extra/usr/lib/systemd/system/gc-desktop-boot-evidence.service",
           "mkosi.extra/etc/NetworkManager/conf.d/90-gc-development.conf",
           "mkosi.extra/etc/sddm.conf.d/90-gc-development.conf"}
PACKAGES = set("systemd systemd-sysv systemd-boot systemd-boot-efi systemd-ukify linux-image-amd64 dracut dbus dbus-user-session kde-plasma-desktop kwin-wayland sddm network-manager pipewire-audio wireplumber dolphin konsole flatpak".split())

def validate(recipe):
    recipe = Path(recipe)
    errors = []
    if recipe.is_symlink() or not recipe.is_dir():
        return ["recipe must be a real directory"]
    seen = set()
    for path in recipe.rglob("*"):
        rel = path.relative_to(recipe).as_posix()
        if path.is_symlink():
            seen.add(rel)
            if rel not in LINKS or str(path.readlink()) != LINKS[rel]:
                errors.append("unexpected symlink: " + rel)
        elif path.is_file():
            seen.add(rel)
            if rel not in REGULAR:
                errors.append("unexpected file: " + rel)
        elif not path.is_dir():
            errors.append("unexpected object: " + rel)
    if seen != REGULAR | set(LINKS):
        errors.append("recipe file inventory mismatch")
    # Never read a symlink from an untrusted recipe.
    if errors:
        return errors
    cfg = configparser.ConfigParser(interpolation=None, strict=True)
    try:
        cfg.read_string((recipe / "mkosi.conf").read_text())
        expected = {
            "Distribution": {"distribution": "debian", "release": "trixie", "architecture": "x86-64"},
            "Output": {"format": "disk", "output": "goreecloud-desktop-os-personal",
                       "outputdirectory": "mkosi.output", "imageid": "goreecloud-desktop-os",
                       "imageversion": "0.1.0-dev.1"},
            "Content": {"bootable": "yes", "bootloader": "systemd-boot",
                        "biosbootloader": "none", "rootpassword": "hashed:!", "autologin": "no",
                        "ssh": "no", "kernelcommandline": "console=tty0 console=ttyS0,115200n8"},
            "Validation": {"checksum": "yes"}}
        if set(cfg.sections()) != set(expected) or cfg.defaults():
            errors.append("unexpected config sections/defaults")
        for section, pairs in expected.items():
            actual = dict(cfg[section])
            if section == "Content":
                packages = actual.pop("packages", "").split(",")
                if set(packages) != PACKAGES or len(packages) != len(PACKAGES):
                    errors.append("package allowlist mismatch")
            if actual != pairs:
                errors.append("configuration mismatch: " + section)
        for rel, expected_text in {
            "mkosi.extra/usr/lib/goreecloud-desktop-os/release":
                "ID=goreecloud-desktop-os\nVERSION=0.1.0-dev.1\nPROFILE=personal\nCHANNEL=development\n",
            "mkosi.extra/etc/NetworkManager/conf.d/90-gc-development.conf":
                "[connectivity]\nenabled=false\n",
            "mkosi.extra/etc/sddm.conf.d/90-gc-development.conf":
                "[Autologin]\nUser=\nSession=\nRelogin=false\n",
            "mkosi.extra/usr/lib/systemd/system/gc-desktop-boot-evidence.service":
                "[Unit]\nDescription=Desktop OS development boot marker (not attestation)\nAfter=local-fs.target\n"
                "[Service]\nType=oneshot\nExecStart=/usr/bin/cat /usr/lib/goreecloud-desktop-os/release\n"
                "StandardOutput=journal+console\nNoNewPrivileges=yes\nProtectSystem=strict\nProtectHome=yes\n"
                "PrivateTmp=yes\n[Install]\nWantedBy=multi-user.target\n"
        }.items():
            if (recipe / rel).read_text() != expected_text:
                errors.append("unexpected overlay content: " + rel)
    except (OSError, UnicodeError, configparser.Error, KeyError) as exc:
        errors.append("invalid recipe: " + type(exc).__name__)
    return errors

def digest(recipe):
    h = hashlib.sha256()
    for rel in sorted(REGULAR | set(LINKS)):
        path = recipe / rel
        payload = (b"L" + str(path.readlink()).encode() if path.is_symlink()
                   else b"F" + path.read_bytes())
        h.update(rel.encode() + b"\0" + str(len(payload)).encode() + b"\0" + payload)
    return h.hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "stage"))
    args = parser.parse_args()
    errors = validate(RECIPE)
    if errors:
        print(json.dumps({"errors": errors}), file=sys.stderr)
        return 1
    receipt = {"schema": 1, "recipe_sha256": digest(RECIPE),
               "image_built": False, "boot_verified": False,
               "desktop_session_verified": False}
    if args.mode == "stage":
        dest = Path(tempfile.mkdtemp(prefix="gc-desktop-recipe-")) / "recipe"
        shutil.copytree(RECIPE, dest, symlinks=True)
        if validate(dest) or digest(dest) != receipt["recipe_sha256"]:
            print("staged recipe verification failed", file=sys.stderr)
            return 1
        receipt["stage"] = str(dest)
    print(json.dumps(receipt, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
