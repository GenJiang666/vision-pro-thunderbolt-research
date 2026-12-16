#!/usr/bin/env python3
"""Bounded SSH/TCP comparison harness for an already SSH-capable receiver.

No credentials or host keys are embedded. This is not the stock-browser method.
Modes setup/cleanup use only a dedicated /var/tmp child directory. cleanup deletes
the two task-created remote files and the local output/benchmark-sample.bin.
Use separate --control-socket paths when comparing ciphers.
"""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time

BASE = Path(__file__).resolve().parent


def options(args, host=None):
    command = ['/usr/bin/ssh', '-o', 'ConnectTimeout=8', '-o', 'StrictHostKeyChecking=' + ('yes' if args.known_hosts else 'ask')]
    command += ['-S', str(args.control_socket) if args.control_socket else 'none']
    if args.known_hosts:
        command += ['-o', 'UserKnownHostsFile=' + str(args.known_hosts.expanduser().resolve())]
    if args.host_key_alias:
        command += ['-o', 'HostKeyAlias=' + args.host_key_alias]
    if args.control_socket and args.mode not in ('connect', 'close'):
        command += ['-o', 'ProxyCommand=false']
    return command


def receiver(args):
    return args.user + '@' + (args.control_host or args.host)


def ssh(args, command, **kwargs):
    return subprocess.run(options(args) + [receiver(args), command], check=True, **kwargs)


def make_sample(args, size):
    args.output.mkdir(parents=True, exist_ok=True)
    sample = args.output/'benchmark-sample.bin'
    digest = hashlib.sha256()
    remaining = size
    with args.file.expanduser().open('rb') as source, sample.open('wb') as destination:
        while remaining:
            data = source.read(min(8*1024*1024, remaining))
            if not data:
                raise ValueError('source file is shorter than the requested sample')
            destination.write(data)
            digest.update(data)
            remaining -= len(data)
    return sample, digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['connect', 'close', 'setup', 'cleanup', 'tcp', 'ssh', 'file', 'scp'])
    parser.add_argument('--host', required=True, help='Data-path IPv4 address on your receiver')
    parser.add_argument('--control-host', help='Optional existing SSH control host, for TCP/setup/cleanup only')
    parser.add_argument('--control-socket', type=Path, help='A socket you create with connect; use a different one per cipher')
    parser.add_argument('--user', default='mobile')
    parser.add_argument('--known-hosts', type=Path)
    parser.add_argument('--host-key-alias')
    parser.add_argument('--cipher', help='Only selects the cipher when a NEW connect session is established')
    parser.add_argument('--file', type=Path, help='Local file for the file/scp sample modes')
    parser.add_argument('--binary', type=Path, default=BASE/'vision-netprobe')
    parser.add_argument('--source', help='Optional sender IPv4 bind address for TCP mode')
    parser.add_argument('--direction', choices=['upload', 'download'], default='upload')
    parser.add_argument('--mib', type=int, default=128)
    parser.add_argument('--buffer', type=int, choices=[32768, 131072, 262144])
    parser.add_argument('--legacy', action='store_true', help='Use legacy scp -O instead of SFTP')
    parser.add_argument('--remote-dir', default='/var/tmp/vision-tb-bench')
    parser.add_argument('--output', type=Path, default=BASE/'output')
    args = parser.parse_args()
    for value in [args.host, args.control_host, args.source]:
        if value:
            try: ipaddress.IPv4Address(value)
            except ValueError: parser.error('addresses must be valid IPv4 literals')
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', args.user):
        parser.error('invalid SSH account name')
    if not re.fullmatch(r'/var/tmp/[a-zA-Z0-9_.-]+', args.remote_dir):
        parser.error('remote-dir must be one named child of /var/tmp')
    if args.remote_dir.rsplit('/', 1)[-1] in ('.', '..'):
        parser.error('invalid remote directory')
    if args.control_host and args.mode not in ('tcp', 'setup', 'cleanup', 'close'):
        parser.error('control-host is only for TCP test control or setup/cleanup')
    if not 1 <= args.mib <= 2048:
        parser.error('mib must be 1..2048')
    if args.mode in ('connect', 'close') and not args.control_socket:
        parser.error('connect/close requires an explicit control-socket')
    if args.mode in ('file', 'scp') and (not args.file or not args.file.expanduser().is_file()):
        parser.error('file/scp requires an existing regular --file')
    remote = args.remote_dir
    q = shlex.quote
    if args.mode == 'connect':
        if args.control_socket.exists():
            parser.error('the control socket already exists; close it or choose a fresh path')
        command = options(args) + ['-M', '-o', 'ControlPersist=600']
        if args.cipher:
            command += ['-c', args.cipher]
        subprocess.run(command + ['-fN', receiver(args)], check=True)
        return
    if args.mode == 'close':
        subprocess.run(options(args) + ['-O', 'exit', receiver(args)], check=True)
        return
    if args.mode == 'setup':
        data = args.binary.read_bytes()
        ssh(args, f'mkdir -p {q(remote)}; cat > {q(remote+"/netprobe")}; chmod 755 {q(remote+"/netprobe")}; ldid -S {q(remote+"/netprobe")}', input=data)
        ssh(args, q(remote+'/netprobe'))
        return
    if args.mode == 'cleanup':
        ssh(args, f'rm -f -- {q(remote+"/netprobe")} {q(remote+"/video-sample.bin")}; rmdir -- {q(remote)}')
        (args.output/'benchmark-sample.bin').unlink(missing_ok=True)
        return
    size = args.mib*1024*1024
    payload = os.urandom(1024*1024)
    if args.mode == 'tcp':
        direction = 'rx' if args.direction == 'upload' else 'tx'
        remote_command = f'{q(remote+"/netprobe")} {direction} {args.host} 52019 {size}'
        control = subprocess.Popen(options(args)+[receiver(args), remote_command], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        ready = control.stdout.readline().strip()
        if not ready.startswith('READY'):
            control.terminate()
            raise RuntimeError('probe did not become ready: '+ready)
        command = ['/usr/bin/nc', '-G', '8', '-w', '45']
        if args.source:
            command += ['-s', args.source]
        command += [args.host, '52019']
        client = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        total = 0
        start = time.monotonic()
        try:
            if args.direction == 'upload':
                while total < size:
                    block = payload[:min(len(payload), size-total)]
                    client.stdin.write(block)
                    total += len(block)
                client.stdin.close()
                if client.stdout.read(1) != b'K':
                    raise RuntimeError('missing receiver acknowledgement')
            else:
                while total < size:
                    block = client.stdout.read(min(len(payload), size-total))
                    if not block: break
                    total += len(block)
                client.stdin.write(b'K')
                client.stdin.close()
            elapsed = time.monotonic()-start
            client.wait(timeout=5)
            out, error = control.communicate(timeout=10)
        except BaseException:
            client.kill()
            control.terminate()
            raise
        print(json.dumps({'mode': 'tcp', 'host': args.host, 'bytes': total, 'seconds': elapsed,
                          'MBps': total/elapsed/1e6, 'Gbps': total/elapsed/125000000, 'receiver': out.strip(), 'stderr': error.strip()}))
        if total != size or client.returncode or control.returncode:
            raise RuntimeError('incomplete TCP transfer')
        return
    if not args.control_socket:
        parser.error('comparison modes require a control-socket established with connect')
    # Fail closed rather than silently opening a different cipher/session if the socket expired.
    if not args.control_socket.exists():
        parser.error('the specified control socket is missing; run connect again')
    destination = '/dev/null' if args.mode == 'ssh' else remote+'/video-sample.bin'
    sample, digest = (None, None) if args.mode == 'ssh' else make_sample(args, size)
    if args.mode != 'ssh':
        ssh(args, 'mkdir -p '+q(remote))
    start = time.monotonic()
    if args.mode == 'scp':
        command = ['/usr/bin/scp', '-q', '-o', 'ControlPath='+str(args.control_socket),
                   '-o', 'BatchMode=yes', '-o', 'ProxyCommand=false',
                   '-o', 'StrictHostKeyChecking='+('yes' if args.known_hosts else 'ask')]
        if args.known_hosts:
            command += ['-o', 'UserKnownHostsFile='+str(args.known_hosts.expanduser().resolve())]
        if args.host_key_alias:
            command += ['-o', 'HostKeyAlias='+args.host_key_alias]
        if args.buffer: command += ['-X', 'buffer='+str(args.buffer)]
        if args.legacy: command += ['-O']
        subprocess.run(command+[str(sample), receiver(args)+':'+destination], check=True)
    else:
        command = f'dd of={q(destination)} bs=1048576 status=none'+(' conv=fsync' if sample else '')
        process = subprocess.Popen(options(args)+['-T', receiver(args), command], stdin=subprocess.PIPE)
        source = sample.open('rb') if sample else None
        try:
            total = 0
            while total < size:
                block = source.read(min(len(payload), size-total)) if source else payload[:min(len(payload), size-total)]
                process.stdin.write(block)
                total += len(block)
            process.stdin.close()
            process.wait(timeout=60)
            if process.returncode: raise RuntimeError('SSH transfer failed')
        except BaseException:
            process.kill()
            raise
        finally:
            if source: source.close()
    elapsed = time.monotonic()-start
    result = {'mode': args.mode, 'host': args.host, 'bytes': size, 'seconds': elapsed,
              'MBps': size/elapsed/1e6, 'Gbps': size/elapsed/125000000,
              'cipher_note': 'Determined by the existing control connection, not changed by this transfer.'}
    if digest:
        remote_hash = subprocess.check_output(options(args)+[receiver(args), 'sha256sum -- '+q(destination)], text=True).split()[0]
        result['sha256_matches'] = digest == remote_hash
        if digest != remote_hash: raise RuntimeError('checksum mismatch')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
