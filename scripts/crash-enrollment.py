#!/usr/bin/env python3
"""Validate one user's optional crash observer before Ansible changes any access."""

import argparse
import base64
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import socket
import stat
import subprocess
import sys
import tempfile
import uuid

DIRECTORY = Path.home() / ".config/dotfiles"
PENDING = DIRECTORY / "crash-peers.pending.json"
ACTIVE = DIRECTORY / "crash-peers.json"
KEY = Path.home() / ".local/state/dotfiles/crash-peer/id_ed25519"
HOST = Path("/etc/ssh/ssh_host_ed25519_key.pub")
AUTHORIZED = Path.home() / ".ssh/authorized_keys"
DNS_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def private_file(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 16384,
            f"Expected a user-owned regular file with mode 0600 for {path.name}.")


def public_key(text):
    return " ".join(text.split()[:2])


def identity():
    private_file(KEY)
    derived = subprocess.check_output(
        ["/usr/bin/ssh-keygen", "-y", "-P", "", "-f", str(KEY)],
        stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, text=True)
    client = public_key(derived)
    require(client == public_key(KEY.with_suffix(".pub").read_text()), "Local observer key mismatch.")
    return {"user": pwd.getpwuid(os.getuid()).pw_name, "host_key": public_key(HOST.read_text()),
            "client_key": client}


def check_destination():
    if os.path.lexists(AUTHORIZED):
        info = AUTHORIZED.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and not info.st_mode & 0o022, "Review the authorized_keys file before enrollment.")
        markers = [line for line in AUTHORIZED.read_bytes().splitlines()
                   if line.rstrip().endswith(b" dot-crash-peer-managed")]
        require(len(markers) <= 1, "Review duplicate managed observer keys before enrollment.")


def initialize():
    os.umask(0o077)
    KEY.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = KEY.parent.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
            "Use a private observer key directory.")
    if not os.path.lexists(KEY) and not os.path.lexists(KEY.with_suffix(".pub")):
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "",
                        "-C", "dot-crash-peer", "-f", str(KEY)], stdin=subprocess.DEVNULL, check=True)
    identity()


def validate(data, hostname, local):
    require(isinstance(data, dict) and set(data) == {"local", "peer"}, "Expected local and peer entries.")
    keys = set()
    for role, record in data.items():
        fields = {"hostname", "address", "user", "host_key", "client_key"}
        extra = {"mirror_connection_uuid", "crashkernel_mib"} if role == "local" else set()
        require(isinstance(record, dict) and fields <= record.keys() <= fields | extra,
                "Missing or unexpected observer fields.")
        require(re.fullmatch(rf"{DNS_LABEL}\.{DNS_LABEL}\.ts\.net", record["hostname"]),
                "Expected a full MagicDNS name.")
        require(re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", record["user"]), "Invalid observer user.")
        require(isinstance(record["address"], str)
                and ipaddress.ip_address(record["address"]) in ipaddress.ip_network("100.64.0.0/10"),
                "Expected a Tailscale IPv4 address.")
        for field in ("host_key", "client_key"):
            key = record[field]
            require(re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]{68}", key)
                    and base64.b64decode(key.split()[1], validate=True).startswith(
                        b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"),
                    "Invalid observer public key.")
            keys.add(key)
        if "crashkernel_mib" in record:
            size = record["crashkernel_mib"]
            require(type(size) is int and 128 <= size <= 8192, "Unexpected crash kernel reservation.")
        if "mirror_connection_uuid" in record:
            value = record["mirror_connection_uuid"]
            require(str(uuid.UUID(value)) == value, "Invalid connection UUID.")
    here, there = data["local"], data["peer"]
    require(here["hostname"].split(".")[0] == hostname
            and here["hostname"].split(".", 1)[1] == there["hostname"].split(".", 1)[1]
            and here["hostname"] != there["hostname"] and here["address"] != there["address"]
            and len(keys) == 4, "Expected two different computers on the same tailnet.")
    require(all(here[k] == local[k] for k in ("user", "host_key", "client_key")),
            "Local computer, account or key changed. Review both identities before re-enrollment.")
    return data


def load(path):
    private_file(path)
    return validate(json.loads(path.read_text()), socket.gethostname(), identity())


def stage(data):
    validate(data, socket.gethostname(), identity())
    DIRECTORY.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.path.lexists(PENDING):
        require(load(PENDING) == data, "Pending pairing differs. Review it before staging a replacement.")
        return
    # Only publish complete files and never replace an existing enrollment.
    with tempfile.NamedTemporaryFile(mode="w", dir=DIRECTORY) as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.flush()
        os.link(stream.name, PENDING)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "stage", "pending", "active"))
    parser.add_argument("--json", action="store_true", help="Emit validated public pairing data for Ansible")
    args = parser.parse_args()
    require(os.geteuid() != 0, "Run as the workstation user.")
    if args.action == "init":
        initialize()
    elif args.action == "stage":
        stage(json.loads(sys.stdin.read(16385)))
    else:
        data = load(PENDING if args.action == "pending" else ACTIVE)
        check_destination()
        if args.json:
            print(json.dumps(data))


if __name__ == "__main__":
    try:
        main()
    except (AttributeError, OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"Crash pairing check failed. {error}" if type(error) is ValueError
                 else "Crash pairing check failed. Check the local keys and private manifest.")
