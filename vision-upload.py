#!/usr/bin/env python3
"""Upload a large file to an already SSH-capable Vision Pro over Thunderbolt IP.

Usage: python3 vision-upload.py LOCAL_FILE /existing/directory/FILE --host IPV4 [--verify]
Reconnects can change the link-local address; always supply your current --host.
The jailbreak SSH environment may expose the real Media directory under /rootfs;
the standard Media path is mapped automatically when its parent is absent.
"""
import argparse
import hashlib
import ipaddress
from pathlib import Path
import shlex
import subprocess
import time
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', help='Absolute remote filename; standard Media paths support /rootfs mapping')
    parser.add_argument('--host', required=True, help='The receiver IPv4 address on the Thunderbolt link')
    parser.add_argument('--user', default='mobile', help='Existing SSH account on the receiver')
    parser.add_argument('--known-hosts', type=Path, help='Optional existing SSH known_hosts file')
    parser.add_argument('--host-key-alias', help='Optional existing identity used to verify this same receiver')
    parser.add_argument('--verify', action='store_true', help='Also compare SHA-256; requires an extra local and remote read')
    args = parser.parse_args()
    source = args.source.expanduser().resolve(strict=True)
    if not source.is_file():
        parser.error('source must be a regular file')
    if (not args.destination.startswith('/') or args.destination.endswith('/')
            or args.destination.rsplit('/', 1)[-1] in ('.', '..')
            or any(c in args.destination for c in '\n\r\x00')):
        parser.error('destination must be an absolute filename without line breaks')
    try:
        ipaddress.IPv4Address(args.host)
    except ValueError:
        parser.error('host must be a valid receiver IPv4 address')
    if not args.user or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.user):
        parser.error('invalid SSH user name')
    if args.known_hosts and not args.known_hosts.expanduser().is_file():
        parser.error('the specified known_hosts file does not exist')
    size = source.stat().st_size
    digest = None
    if args.verify:
        print('Computing the local SHA-256...', flush=True)
        with source.open('rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
    upload_id = uuid.uuid4().hex
    # Link the completed file into place without replacing an existing file.
    remote = [
        'set -eu',
        'dest=' + shlex.quote(args.destination),
        'parent=${dest%/*}',
        'test -n "$parent" || parent=/',
        # Only map the known Media tree, preserving all other requested paths.
        'if test ! -d "$parent"; then\n'
        '  case "$dest" in\n'
        '    /var/mobile/Media/*|/private/var/mobile/Media/*)\n'
        '      if test -d "/rootfs$parent"; then dest="/rootfs$dest"; parent=${dest%/*}; fi\n'
        '      ;;\n'
        '  esac\n'
        'fi',
        'test -d "$parent" || { printf "Destination directory does not exist: %s\\n" "$parent" >&2; exit 72; }',
        'test -w "$parent" || { printf "Destination directory is not writable: %s\\n" "$parent" >&2; exit 77; }',
        'parent=$(cd "$parent" && pwd -P)',
        'dest="$parent/${dest##*/}"',
        'if test -e "$dest" || test -L "$dest"; then printf "%s\\n" "The destination already exists; refusing to overwrite it." >&2; exit 73; fi',
        'printf "Resolved destination: %s\\n" "$dest"',
        'tmp="$dest.upload-' + upload_id + '"',
        "trap 'rm -f -- \"$tmp\"' EXIT",
        "trap 'exit 130' HUP INT TERM",
        'dd of="$tmp" bs=1048576 conv=fsync status=progress',
        'actual=$(wc -c < "$tmp")',
        f'test "$actual" -eq {size} || {{ printf "Byte-count mismatch: expected {size}, received %s\\n" "$actual" >&2; exit 74; }}',
    ]
    if digest:
        remote += ['printf "%s\\n" "Checking the receiver SHA-256..."',
                   'actual_hash=$(sha256sum -- "$tmp")',
                   'actual_hash=${actual_hash%% *}',
                   'test "$actual_hash" = ' + shlex.quote(digest) +
                   ' || { printf "%s\\n" "SHA-256 mismatch; the destination was not published." >&2; exit 74; }']
    remote += ['ln -- "$tmp" "$dest"', 'rm -- "$tmp"', 'trap - EXIT',
               'printf "%s\\n" "Upload complete. Byte count verified."']
    command = ['/usr/bin/ssh', '-4', '-T', '-c', 'aes128-gcm@openssh.com',
        '-o', 'Compression=no', '-o', 'ControlMaster=no', '-o', 'ControlPath=none',
        '-o', 'ConnectTimeout=8', '-o', 'StrictHostKeyChecking=' + ('yes' if args.known_hosts else 'ask')]
    if args.known_hosts:
        command += ['-o', 'UserKnownHostsFile=' + str(args.known_hosts.expanduser().resolve())]
    if args.host_key_alias:
        command += ['-o', 'HostKeyAlias=' + args.host_key_alias]
    command += [args.user + '@' + args.host, '\n'.join(remote)]
    print(f'Uploading {size / 1e9:.2f} GB → {args.host}:{args.destination}', flush=True)
    start = time.monotonic()
    try:
        with source.open('rb') as f:
            subprocess.run(command, stdin=f, check=True)
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f'Upload failed (SSH exit code {exc.returncode}). See the receiver message above.') from None
    print(f'Elapsed {time.monotonic() - start:.1f} seconds (including authentication, writes, and optional remote verification).')
    if digest:
        print('SHA-256 verified: ' + digest)


if __name__ == '__main__':
    main()
