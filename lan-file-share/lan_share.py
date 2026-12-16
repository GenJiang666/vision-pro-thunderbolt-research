#!/usr/bin/env python3
"""Read-only directory sharing over HTTP, with file-descriptor path containment."""
import datetime as dt
import errno
from email.utils import formatdate, parsedate_to_datetime
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from urllib.parse import quote, unquote, urlsplit
import uuid

ASSETS = Path(__file__).resolve().parent / 'assets'
FOLDER_ICON = '<svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3Z"/></svg>'
FILE_ICON = '<svg viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6Z"/><path d="M14 3v5h4M9 12h6M9 16h6"/></svg>'


def readable_size(size):
    value = float(size)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB', 'PB'):
        if value < 1000 or unit == 'PB':
            return f'{int(value)} B' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1000


def local_addresses(bind, port):
    """List active physical/Thunderbolt IPv4 addresses; omit VPN and VM adapters."""
    if bind not in ('0.0.0.0', ''):
        return [{'interface': 'local' if bind == '127.0.0.1' else 'Selected interface',
                 'label': 'This Mac' if bind == '127.0.0.1' else 'Network',
                 'address': bind, 'url': f'http://{bind}:{port}/'}]
    result = []
    try:
        output = subprocess.check_output(['/sbin/ifconfig', '-a'], text=True, timeout=3)
        for block in re.split(r'\n(?=\S)', output):
            match = re.match(r'([^:]+):.*flags=.*<([^>]+)>', block)
            if not match:
                continue
            name, flags = match.groups()
            if 'UP' not in flags.split(',') or 'status: inactive' in block:
                continue
            if not (re.fullmatch(r'en\d+', name) or name == 'bridge0'):
                continue
            for address in re.findall(r'^\s+inet (\d+\.\d+\.\d+\.\d+) ', block, re.M):
                ip = ipaddress.ip_address(address)
                if ip.is_loopback or ip.is_unspecified:
                    continue
                label = 'Thunderbolt bridge' if name == 'bridge0' else ('Wi-Fi / LAN' if name == 'en0' else 'Wired network')
                result.append({'interface': name, 'label': label, 'address': address,
                               'url': f'http://{address}:{port}/'})
    except (OSError, subprocess.SubprocessError):
        try:
            for entry in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                address = entry[4][0]
                if not ipaddress.ip_address(address).is_loopback:
                    result.append({'interface': 'LAN', 'label': 'Local network', 'address': address,
                                   'url': f'http://{address}:{port}/'})
        except OSError:
            pass
    unique = {row['address']: row for row in result}
    ordered = sorted(unique.values(), key=lambda row: (ipaddress.ip_address(row['address']).is_link_local,
                                                        row['interface'] != 'en0', row['address']))
    return ordered or [{'interface': 'lo0', 'label': 'This Mac', 'address': '127.0.0.1',
                        'url': f'http://127.0.0.1:{port}/'}]


class ShareState:
    def __init__(self, root, emit=None):
        self.root = Path(root).expanduser().resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('Choose a folder.')
        self.root_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        self.emit = emit or (lambda event: None)

    def close(self):
        if self.root_fd is not None:
            os.close(self.root_fd)
            self.root_fd = None

    @staticmethod
    def parts(relative):
        if relative.startswith('/') or '\x00' in relative:
            raise PermissionError('The path is outside the shared folder.')
        parts = relative.rstrip('/').split('/') if relative.rstrip('/') else []
        if any(part in ('', '.', '..') for part in parts):
            raise PermissionError('The path is outside the shared folder.')
        return parts

    def directory_fd(self, parts):
        current = os.dup(self.root_fd)
        try:
            for part in parts:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
                os.close(current)
                current = child
            return current
        except BaseException:
            os.close(current)
            raise

    def open_file(self, relative):
        parts = self.parts(relative)
        if not parts:
            raise PermissionError('Choose a file.')
        directory = self.directory_fd(parts[:-1])
        try:
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        finally:
            os.close(directory)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            raise PermissionError('This item is not a regular file.')
        return os.fdopen(fd, 'rb')

    def listing(self, relative):
        parts = self.parts(relative)
        directory = self.directory_fd(parts)
        entries = []
        try:
            with os.scandir(directory) as iterator:
                for entry in iterator:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    is_directory = stat.S_ISDIR(info.st_mode)
                    if not is_directory and not stat.S_ISREG(info.st_mode):
                        continue
                    path = '/'.join(parts + [entry.name])
                    entries.append({'name': entry.name, 'path': path, 'directory': is_directory,
                                    'size': info.st_size, 'modified': info.st_mtime})
        finally:
            os.close(directory)
        return sorted(entries, key=lambda item: (not item['directory'], item['name'].casefold(), item['name']))


def directory_page(state, relative):
    entries = state.listing(relative)
    parts = state.parts(relative)
    root_name = state.root.name or str(state.root)
    title = parts[-1] if parts else root_name
    escape = html.escape
    crumbs = [f'<a href="/browse/">{escape(root_name)}</a>']
    for index, name in enumerate(parts):
        url = '/browse/' + quote('/'.join(parts[:index+1]), safe='/') + '/'
        crumbs += ['<span class="separator">/</span>', f'<a href="{url}">{escape(name)}</a>']
    rows = []
    for item in entries:
        name = escape(item['name'], quote=True)
        kind = 'folder' if item['directory'] else 'file'
        url = ('/browse/' if item['directory'] else '/download/') + quote(item['path'], safe='/')
        if item['directory']:
            url += '/'
        modified = dt.datetime.fromtimestamp(item['modified']).strftime('%Y-%m-%d %H:%M')
        size = 'Folder' if item['directory'] else readable_size(item['size'])
        action = 'Open' if item['directory'] else 'Download'
        download = '' if item['directory'] else ' download'
        rows.append(f'''<tr class="entry-row" data-name="{name}">
<td><a class="file-name" href="{url}"{download}><span class="entry-icon {kind}">{FOLDER_ICON if item['directory'] else FILE_ICON}</span><span>{name}</span></a></td>
<td class="size">{size}</td><td class="modified">{modified}</td>
<td class="action"><a href="{url}"{download}>{action}<span aria-hidden="true"> {'→' if item['directory'] else '↓'}</span></a></td></tr>''')
    folders = sum(item['directory'] for item in entries)
    files = len(entries)-folders
    up = ''
    if parts:
        parent = '/browse/' + (quote('/'.join(parts[:-1]), safe='/') + '/' if len(parts) > 1 else '')
        up = f'<a class="back-link" href="{parent}">← Back to parent</a>'
    body = '\n'.join(rows)
    empty = '<div class="empty-state">This folder is empty.</div>' if not entries else ''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light">
<title>{escape(title)} · LAN File Share</title><link rel="stylesheet" href="/assets/share.css"></head>
<body><main class="shell"><header class="masthead"><a class="brand" href="/browse/">{FOLDER_ICON}<span>LAN File Share</span></a><span class="status"><i></i>Sharing</span></header>
<section class="hero"><div><p class="eyebrow">FROM YOUR COMPUTER TO YOUR DEVICES</p><h1>{escape(title)}</h1><p class="description">Browse folders. Click a file to download it.</p></div><div class="hero-mark">{FOLDER_ICON}</div></section>
<section class="browser"><div class="browser-top"><nav class="breadcrumbs" aria-label="Folder navigation">{''.join(crumbs)}</nav>
<label class="search"><span aria-hidden="true">⌕</span><input id="search" type="search" placeholder="Search this folder" aria-label="Search this folder" autocomplete="off"></label></div>
<div class="folder-summary">{up}<span id="summary" data-total="{len(entries)}">{folders} folders · {files} files</span></div>
<div class="table-scroll"><table><thead><tr><th>Name</th><th class="size">Size</th><th class="modified">Modified</th><th class="action"></th></tr></thead><tbody>{body}</tbody></table></div>{empty}
<div id="no-results" class="empty-state" hidden>No matching files.</div></section>
<footer>Served directly from your computer - large files and range requests supported</footer></main><script src="/assets/share.js" defer></script></body></html>'''.encode('utf-8')


def byte_range(header, size):
    match = re.fullmatch(r'bytes=(\d*)-(\d*)', header or '')
    if not match or not any(match.groups()) or not size:
        raise ValueError('invalid range')
    start, end = match.groups()
    if not start:
        count = int(end)
        if count <= 0:
            raise ValueError('empty suffix')
        return max(0, size-count), size-1
    left, right = int(start), min(int(end), size-1) if end else size-1
    if left > right or left >= size:
        raise ValueError('unsatisfied range')
    return left, right


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *args):
            pass

        def send_headers(self, code, length, content_type='text/html; charset=utf-8', extra=None):
            self.send_response(code)
            for key, value in {'Content-Length': str(length), 'Content-Type': content_type,
                               'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-cache',
                               'Connection': 'close', **(extra or {})}.items():
                self.send_header(key, value)
            self.end_headers()

        def error_page(self, status, message, head=False):
            body = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                    '<title>File unavailable</title><link rel="stylesheet" href="/assets/share.css">'
                    f'<main class="shell"><h1>{html.escape(message)}</h1><p><a href="/browse/">Back to the shared folder →</a></p></main>').encode()
            self.send_headers(status, len(body))
            if not head:
                self.wfile.write(body)

        def do_HEAD(self):
            self.respond(head=True)

        def do_GET(self):
            self.respond()

        def respond(self, head=False):
            self.connection.settimeout(45)
            try:
                path = unquote(urlsplit(self.path).path, encoding='utf-8', errors='strict')
                if path in ('/favicon.ico',):
                    self.send_headers(204, 0, 'image/x-icon')
                elif path in ('/assets/share.css', '/assets/share.js'):
                    content = (ASSETS / path.rsplit('/', 1)[1]).read_bytes()
                    content_type = 'text/css; charset=utf-8' if path.endswith('.css') else 'text/javascript; charset=utf-8'
                    self.send_headers(200, len(content), content_type)
                    if not head:
                        self.wfile.write(content)
                elif path == '/' or path.startswith('/browse/'):
                    relative = '' if path == '/' else path[len('/browse/'):]
                    body = directory_page(state, relative)
                    self.send_headers(200, len(body))
                    if not head:
                        self.wfile.write(body)
                elif path.startswith('/download/'):
                    self.download(path[len('/download/'):], head)
                else:
                    self.error_page(404, 'Page not found.', head)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass
            except (UnicodeError, ValueError):
                self.error_page(400, 'Invalid file path.', head)
            except OSError as error:
                if error.errno in (errno.EACCES, errno.EPERM, errno.ELOOP, errno.ENOTDIR) or isinstance(error, PermissionError):
                    self.error_page(403, 'This item cannot be accessed.', head)
                elif error.errno == errno.ENOENT:
                    self.error_page(404, 'The file was moved or does not exist.', head)
                else:
                    self.error_page(500, 'The file could not be read.', head)

        def download(self, relative, head):
            with state.open_file(relative) as source:
                info = os.fstat(source.fileno())
                size = info.st_size
                etag = f'"{info.st_ino:x}-{size:x}-{info.st_mtime_ns:x}"'
                modified = formatdate(info.st_mtime, usegmt=True)
                name = relative.rsplit('/', 1)[-1]
                fallback = re.sub(r'[^a-zA-Z0-9._-]', '_', name)[:120] or 'download'
                headers = {'Accept-Ranges': 'bytes', 'ETag': etag, 'Last-Modified': modified,
                           'Content-Disposition': f'attachment; filename="{fallback}"; filename*=UTF-8\'\'{quote(name, safe="")}' }
                left, right, status_code = 0, size-1, 200
                requested = self.headers.get('Range')
                if_range = self.headers.get('If-Range')
                allow_range = not if_range or if_range == etag
                if if_range and not if_range.startswith(('"', 'W/')):
                    try:
                        allow_range = int(info.st_mtime) <= parsedate_to_datetime(if_range).timestamp()
                    except (TypeError, ValueError, OverflowError):
                        allow_range = False
                if requested and allow_range:
                    try:
                        left, right = byte_range(requested, size)
                    except ValueError:
                        self.send_headers(416, 0, 'application/octet-stream', {'Content-Range': f'bytes */{size}'})
                        return
                    status_code = 206
                    headers['Content-Range'] = f'bytes {left}-{right}/{size}'
                count = max(0, right-left+1)
                self.send_headers(status_code, count, 'application/octet-stream', headers)
                if head:
                    return
                self.wfile.flush()
                transfer = uuid.uuid4().hex
                event = {'id': transfer, 'name': relative, 'expected': count, 'peer': self.client_address[0]}
                state.emit({'event': 'download_started', **event})
                start = time.monotonic()
                reported = start
                total = 0
                try:
                    while total < count:
                        sent = self.connection.sendfile(source, offset=left+total, count=min(count-total, 8*1024*1024))
                        if not sent:
                            raise OSError('file shortened during transfer')
                        total += sent
                        now = time.monotonic()
                        if now-reported >= 0.5:
                            state.emit({'event': 'download_progress', **event, 'bytes': total})
                            reported = now
                except (OSError, TimeoutError):
                    state.emit({'event': 'download_aborted', **event, 'bytes': total})
                    return
                state.emit({'event': 'download_finished', **event, 'bytes': total, 'seconds': time.monotonic()-start})
    return Handler


def serve_directory(root, bind='0.0.0.0', port=8765, fallback_port=False, json_output=False):
    output_lock = threading.Lock()

    def emit(event):
        event['time'] = dt.datetime.now().astimezone().isoformat()
        with output_lock:
            if json_output:
                print(json.dumps(event, ensure_ascii=False), flush=True)
            elif event['event'] == 'download_finished':
                print(f'Sent {event["name"]} · {readable_size(event["bytes"])}', flush=True)

    state = ShareState(root, emit)
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64
        allow_reuse_address = True
    server = None
    try:
        try:
            server = Server((bind, port), make_handler(state))
        except OSError as error:
            if error.errno != errno.EADDRINUSE or not fallback_port:
                raise
            server = Server((bind, 0), make_handler(state))
        actual_port = server.server_port
        ready = {'event': 'ready', 'root': str(state.root), 'name': state.root.name,
                 'port': actual_port, 'urls': local_addresses(bind, actual_port)}
        if json_output:
            emit(ready)
        else:
            print(f'Sharing: {state.root}\nOpen one of these URLs from a local device:', flush=True)
            for row in ready['urls']:
                print(f'  {row["label"]}：{row["url"]}', flush=True)
            print('Press Ctrl+C to stop sharing.', flush=True)
        if threading.current_thread() is threading.main_thread():
            def shutdown(*_):
                threading.Thread(target=server.shutdown, daemon=True).start()
            signal.signal(signal.SIGTERM, shutdown)
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass
    finally:
        if server:
            server.server_close()
        state.close()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--bind', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--fallback-port', action='store_true')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        serve_directory(args.directory, args.bind, args.port, args.fallback_port, args.json)
    except (OSError, ValueError) as error:
        print(json.dumps({'event': 'error', 'message': str(error)}, ensure_ascii=False), flush=True)
        raise SystemExit(1) from None
