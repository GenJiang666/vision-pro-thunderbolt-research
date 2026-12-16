#!/usr/bin/env python3
"""Inspect Thunderbolt availability and serve one file to stock visionOS Safari.

This uses an existing IP interface. It does not patch or enable device drivers.
"""
import argparse
import datetime
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, quote, urlsplit

BASE = Path(__file__).resolve().parent
OUTPUT = BASE/'output'


def run(command, timeout=30):
    proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    return {'exit_code': proc.returncode, 'stdout': proc.stdout, 'stderr': proc.stderr}


def inspect():
    now = datetime.datetime.now().astimezone().isoformat()
    ifaces = run(['/sbin/ifconfig', '-a'])
    thunderbolt = run(['/usr/sbin/system_profiler', 'SPThunderboltDataType', '-detailLevel', 'mini'])
    registry = run(['/usr/sbin/ioreg', '-r', '-c', 'AppleThunderboltIPConnection', '-l', '-w', '0'])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    devices_path = OUTPUT / 'devices.private.json'
    devices = run(['xcrun', 'devicectl', 'list', 'devices', '--json-output', str(devices_path)])
    summary = []
    if devices['exit_code'] == 0 and devices_path.is_file():
        data = json.loads(devices_path.read_text())
        for device in data.get('result', {}).get('devices', []):
            props = device.get('properties', {})
            connection = props.get('connection', {})
            version = device.get('deviceProperties', {}).get('osVersionNumber')
            summary.append({'name': props.get('state', {}).get('name'),
                'identifier': device.get('identifier'), 'visionOS': version,
                'transport': connection.get('transportType'), 'state': connection.get('state')})
    return {'time': now, 'devices': summary, 'thunderbolt': thunderbolt,
        'thunderbolt_ip_connections': registry, 'interfaces': ifaces,
        'device_query': devices}


def interface_address(interface):
    if not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9]*', interface):
        raise ValueError('invalid interface name')
    result = run(['/sbin/ifconfig', interface])
    addresses = re.findall(r'^\s+inet (\d+\.\d+\.\d+\.\d+) ', result['stdout'], re.M)
    if result['exit_code'] or not addresses:
        raise ValueError(f'{interface} has no IPv4 address; inspect the connection first')
    return addresses[0]


PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vision Pro Wired Transfer Test</title>
<style>body{font:18px system-ui;max-width:760px;margin:60px auto;padding:24px;
color:#17213a;background:#f5f7fb}button,a{display:inline-block;background:#155ee7;
color:white;padding:14px 20px;border:0;border-radius:12px;font:inherit;margin:8px 8px 8px 0;
text-decoration:none}pre{white-space:pre-wrap;background:white;padding:20px;border-radius:12px}
</style><h1>Vision Pro Wired Transfer Test</h1>
<p>Mac server: <b>__ADDRESS__</b> · Interface: <b>__INTERFACE__</b></p>
<p>File: __FILENAME__（__SIZE__ GB）</p>
<button id="test">Test a 128 MiB network download</button>
<a href="file" download="__FILENAME__">Download the file</a>
<pre id="result">Run the network test first. Test data is received and discarded, not saved to disk.</pre>
<p>Find downloaded files in Safari Downloads or the Files app. This page uses an existing system network interface.</p>
<script>
const button=document.querySelector('#test'), result=document.querySelector('#result');
button.onclick=async()=>{
  button.disabled=true;result.textContent='Testing...';let total=0;
  try {
    const start=performance.now(), response=await fetch('bench?bytes=134217728',{cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    const reader=response.body.getReader();
    while(true){const {value,done}=await reader.read();if(done)break;total+=value.byteLength;}
    const seconds=(performance.now()-start)/1000;
    if(total!==134217728)throw Error('Incomplete byte count: '+total);
    const stats={bytes:total,seconds,MBps:total/seconds/1e6,Mbps:total*8/seconds/1e6};
    result.textContent=`Received ${(total/1048576).toFixed(0)} MiB\nElapsed ${seconds.toFixed(3)} seconds\nAverage ${stats.MBps.toFixed(1)} MB/s（${stats.Mbps.toFixed(0)} Mbps）\nBrowser receive test only; disk writes are not measured.`;
    await fetch('result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(stats)});
  }catch(error){result.textContent='Test failed: '+error.message;}
  finally{button.disabled=false;}
};
</script></html>'''


def serve(args):
    source = args.file.expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError('file must be a regular file')
    address = args.bind or interface_address(args.interface)
    ipaddress.IPv4Address(address)
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.session.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(24)
    prefix = '/' + token + '/'
    size = source.stat().st_size
    page = PAGE.replace('__ADDRESS__', html.escape(address)).replace('__INTERFACE__', html.escape(args.interface))
    page = page.replace('__FILENAME__', html.escape(source.name, quote=True)).replace('__SIZE__', f'{size/1e9:.2f}').encode()
    random_block = os.urandom(1024*1024)
    log_lock = threading.Lock()

    def record(event):
        event['time'] = datetime.datetime.now().astimezone().isoformat()
        line = json.dumps(event, ensure_ascii=False)
        with log_lock:
            print(line, flush=True)
            with args.log.open('a') as log:
                log.write(line + '\n')

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, fmt, *values):
            # Keep the random access token out of routine HTTP logs.
            pass

        def send_headers(self, code, length, content_type, extra=None):
            self.send_response(code)
            self.send_header('Content-Length', str(length))
            self.send_header('Content-Type', content_type)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Connection', 'close')
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()

        def route(self):
            path = urlsplit(self.path).path
            if not path.startswith(prefix):
                return None
            return path[len(prefix):]

        def do_HEAD(self):
            self.respond(head=True)

        def do_GET(self):
            try:
                self.respond()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                record({'event': 'client_disconnected', 'peer': self.client_address[0]})

        def respond(self, head=False):
            self.connection.settimeout(45)
            route = self.route()
            if route == '':
                self.send_headers(200, len(page), 'text/html; charset=utf-8')
                if not head:
                    self.wfile.write(page)
                record({'event': 'page', 'peer': self.client_address[0]})
                return
            if route == 'bench':
                try:
                    count = int(parse_qs(urlsplit(self.path).query).get('bytes', ['134217728'])[0])
                    if not 1024 <= count <= 256*1024*1024:
                        raise ValueError()
                except ValueError:
                    self.send_headers(400, 0, 'text/plain')
                    return
                self.send_headers(200, count, 'application/octet-stream')
                if head:
                    return
                start = time.monotonic()
                remaining = count
                while remaining:
                    block = random_block[:min(len(random_block), remaining)]
                    self.wfile.write(block)
                    remaining -= len(block)
                record({'event': 'bench_sent', 'peer': self.client_address[0], 'bytes': count,
                    'server_seconds': time.monotonic()-start})
                return
            if route == 'file':
                offset, end, code = 0, size-1, 200
                extra = {'Accept-Ranges': 'bytes',
                    'Content-Disposition': "attachment; filename*=UTF-8''" + quote(source.name, safe='')}
                if 'Range' in self.headers:
                    match = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers['Range'])
                    if not match or not any(match.groups()):
                        self.send_headers(416, 0, 'application/octet-stream', {'Content-Range': f'bytes */{size}'})
                        return
                    left, right = match.groups()
                    if left:
                        offset = int(left)
                        end = min(int(right), size-1) if right else size-1
                    else:
                        offset = max(0, size-int(right))
                    if offset > end or end < 0:
                        self.send_headers(416, 0, 'application/octet-stream', {'Content-Range': f'bytes */{size}'})
                        return
                    code = 206
                    extra['Content-Range'] = f'bytes {offset}-{end}/{size}'
                count = max(0, end-offset+1)
                self.send_headers(code, count, 'application/octet-stream', extra)
                if head:
                    return
                self.wfile.flush()
                start = time.monotonic()
                with source.open('rb') as f:
                    sent = self.connection.sendfile(f, offset=offset, count=count) if count else 0
                record({'event': 'file_sent', 'peer': self.client_address[0], 'bytes': sent,
                    'offset': offset, 'server_seconds': time.monotonic()-start})
                return
            self.send_headers(404, 0, 'text/plain')

        def do_POST(self):
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                self.send_headers(400, 0, 'text/plain')
                return
            if self.route() != 'result' or not 0 < length <= 2048:
                self.send_headers(400, 0, 'text/plain')
                return
            try:
                stats = json.loads(self.rfile.read(length))
                if not isinstance(stats, dict):
                    raise ValueError()
                record({'event': 'browser_result', 'peer': self.client_address[0], 'reported': stats})
                self.send_headers(204, 0, 'text/plain')
            except (ValueError, json.JSONDecodeError):
                self.send_headers(400, 0, 'text/plain')

    server = ThreadingHTTPServer((address, args.port), Handler)
    server.daemon_threads = True
    url = f'http://{address}:{server.server_port}{prefix}'
    args.session.write_text(json.dumps({'url': url, 'interface': args.interface,
        'bind': address, 'port': server.server_port, 'file': str(source)}, ensure_ascii=False, indent=2))
    print('Open this URL in Safari on the stock Vision Pro:\n' + url, flush=True)
    print('The server is bound to the selected address. Press Ctrl+C to stop.', flush=True)
    timer = threading.Timer(args.duration, server.shutdown)
    timer.daemon = True
    timer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        timer.cancel()
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    check = sub.add_parser('inspect')
    check.add_argument('--output', type=Path, default=OUTPUT/'inspection.private.json')
    host = sub.add_parser('serve')
    host.add_argument('--file', type=Path, required=True, help='One local file to make available for download')
    host.add_argument('--interface', default='bridge0')
    host.add_argument('--bind', help='Override bind address, e.g. 127.0.0.1 for local verification')
    host.add_argument('--port', type=int, default=8765)
    host.add_argument('--duration', type=int, default=3600)
    host.add_argument('--log', type=Path, default=OUTPUT/'browser-events.private.jsonl')
    host.add_argument('--session', type=Path, default=OUTPUT/'session.private.json')
    share = sub.add_parser('share', help='Share a directory to any LAN browser')
    share.add_argument('directory', type=Path)
    share.add_argument('--bind', default='0.0.0.0')
    share.add_argument('--port', type=int, default=8765)
    share.add_argument('--fallback-port', action='store_true')
    share.add_argument('--json', action='store_true', help='Structured events for the desktop app')
    args = parser.parse_args()
    if args.mode == 'inspect':
        result = inspect()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps({'devices': result['devices'], 'thunderbolt': result['thunderbolt']['stdout'],
            'saved': str(args.output)}, ensure_ascii=False, indent=2))
    elif args.mode == 'share':
        sys.path.insert(0, str(BASE/'lan-file-share'))
        from lan_share import serve_directory
        try:
            serve_directory(args.directory, args.bind, args.port, args.fallback_port, args.json)
        except (OSError, ValueError) as error:
            print(json.dumps({'event': 'error', 'message': str(error)}, ensure_ascii=False), flush=True)
            raise SystemExit(1) from None
    else:
        serve(args)


if __name__ == '__main__':
    main()
