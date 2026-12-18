# LAN File Share

**English** | [简体中文](README.zh-CN.md)

A small native Mac window and a Python HTTP server for sharing an existing folder. Drop a folder into the window, then use a local browser to navigate its subfolders and download files. The file contents are read in place rather than imported or copied first.

## Run

From the repository root:

```sh
python3 lan-file-share/build.py
open LANFileShare.app
```

Choose or drop a folder. The window shows available local network links, a selectable QR code, a copy action, download counters, and controls to stop or restart sharing. Closing the window stops the server.

The build uses Xcode Command Line Tools, SwiftUI/AppKit, and the current Mac architecture. The deployment target is macOS 13. The app uses an existing Python 3 installation at runtime, checking standard Homebrew and system locations; it does not bundle a Python runtime. Local ad-hoc signing is for development, not notarized distribution.

![Mac folder-sharing window](../assets/mac-app-demo.png)

Synthetic demo screenshots: [desktop browser](../assets/browser-demo.png) and [compact browser](../assets/browser-compact-demo.png). The displayed loopback URL illustrates local testing; another device needs one of the app's reachable network URLs.

## Command line

```sh
python3 vision-stock-transfer.py share "/path/to/folder"
```

The default port is 8765. The window automatically chooses an available port if that port is occupied; always use the URL it displays. For a specific interface/address:

```sh
python3 vision-stock-transfer.py share "/path/to/folder" --bind 169.254.10.1 --port 9000
```

The address above is an example. Substitute your actual reachable address.

## Features and scope

- Folder navigation, breadcrumbs, filename search within the current directory, sizes, and modification times.
- Responsive desktop and narrow browser layouts.
- GET/HEAD, single HTTP byte ranges, ETag, Last-Modified, and If-Range.
- Large-file offsets above 4 GB and simultaneous clients.
- File-descriptor-relative path traversal with `O_NOFOLLOW`; ordinary files and directories only. Symlinks and special files are omitted.
- Read-only plain HTTP. No remote upload, edit, delete, password, or Internet-hosting features.

Anyone who can reach the folder server can browse the selected directory, including its ordinary hidden files. The single-file research server uses a different random-path workflow. Select a directory intended for local sharing, and stop the service when finished.

The general folder tool listens on local interfaces; selecting a QR code selects which URL to share, not which operating-system route every future client uses. Use the Thunderbolt URL and verify the peer route for a Thunderbolt experiment.

## Checks

```sh
python3 lan-file-share/tests/test_server.py
python3 lan-file-share/build.py --checks
python3 scripts/make_demo.py "/tmp/vp-thunderbolt-demo/Sample Library"
lan-file-share/build-cache/desktop-checks \
  "/tmp/vp-thunderbolt-demo/Sample Library" \
  "$PWD/output/ui-verification" \
  "$PWD/vision-stock-transfer.py"
```

The UI check uses synthetic files and a loopback-only server. It opens a temporary window, exercises folder drops and real HTTP downloads, tests browser search/navigation and the compact layout, checks stopping and root replacement, and writes screenshots before exiting. These screenshots illustrate the utility, not the physical-device performance results.
