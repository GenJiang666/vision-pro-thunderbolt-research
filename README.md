# First-generation Apple Vision Pro Developer Strap: Thunderbolt IP case study

**English** | [简体中文](README.zh-CN.md)

**This experiment used the original, first-generation Apple Vision Pro Developer Strap, not the second-generation strap.** Accessory generation was identified by its owner. It exposed a working Thunderbolt IP link on a non-jailbroken M2 Vision Pro running visionOS 26.5. Safari received a 128 MiB test payload at approximately **9.10 Gbps** in one short network test.

This repository documents the experiment and provides the tools to reproduce it. The connection was already available: no firmware modification, driver patch, or system-level unlock was applied.

![Results and measurement boundaries](assets/results-card.svg)

## The results, with their measurement boundaries

| Environment | Operation | Data | Time | Observed rate | What this establishes |
| --- | --- | ---: | ---: | ---: | --- |
| **Stock visionOS 26.5** | Safari HTTP receive-and-discard | 128 MiB | 0.118 s | **9.10 Gbps / 1,137 MB/s** | Short browser receive throughput; no disk writes |
| **Stock visionOS 26.5** | Full-file HTTP send | 75.38 GB | 220.125 s | **342 MB/s / 2.74 Gbps** | Server-side send timing; no client checksum or disk-sync evidence |
| **Separate, already-jailbroken visionOS 1.0 device** | AES-128-GCM SSH file write with receiver `fsync` | 75.38 GB | 70.776 s | **1,065 MB/s / 8.52 Gbps** | Receiver write timing; SHA-256 match checked separately |

**Do not combine these into a claim of sustained 1 GB/s writes on stock visionOS.** They are different environments and measurement boundaries. The 20 Gb/s value reported by macOS is a negotiated link property, not a measured file-copy rate.

The main observation is that **a USB 2.0 device reporting 480 Mbps can coexist with a separate, usable Thunderbolt IP service on the same setup**. A tool that uses one service does not necessarily exercise the other.

## How it works

```mermaid
flowchart LR
    F[File on the Mac] --> H[HTTP server bound to the Thunderbolt address]
    H --> T[Thunderbolt IP / TCP]
    T --> S[Safari on stock visionOS]
    S --> D[Browser receive test or normal file download]
```

macOS reported a connected `RealityDevice14,1`, a 20 Gb/s link, and an **Internet Protocol** service. The HTTP server listened on the Mac's Thunderbolt IPv4 address. Requests came from the headset's link-local address, and a route lookup selected `bridge0` with an active Thunderbolt member.

Safari used ordinary HTTP. Existing Apple transfer tools were not modified, and the test does not establish which path every Apple tool uses.

## Try the stock-device experiment

On the Mac, connect the headset and inspect the link:

```sh
python3 vision-stock-transfer.py inspect
```

Confirm **Device connected**, a Thunderbolt link, and **Internet Protocol** under:

```sh
system_profiler SPThunderboltDataType
ifconfig bridge0
```

Then serve a file you are willing to make available to the connected device:

```sh
python3 vision-stock-transfer.py serve --file "/path/to/test-file.bin" --interface bridge0
```

Open the printed URL in Vision Pro Safari. Click **Test a 128 MiB network download**. The test counts the received bytes, discards the chunks, and reports client-side elapsed time back to the Mac.

Use the **Thunderbolt address**, not the Mac's Wi-Fi address. Interface names and addresses vary. The tested device had Developer Mode enabled; it was used to open Safari through normal development tooling. A separate Developer-Mode-disabled run was not recorded.

See [the reproduction guide](docs/REPRODUCE.md) for route verification, larger transfers, and the optional SSH comparison.

## Included tools

| Tool | Purpose |
| --- | --- |
| [vision-stock-transfer.py](vision-stock-transfer.py) | Link inspection, a bounded browser benchmark, and single-file HTTP serving |
| [LAN File Share](lan-file-share/README.md) | A native Mac drag-and-drop folder-sharing window plus a browser directory UI |
| [vision-upload.py](vision-upload.py) | Optional SSH streaming to an **already SSH-capable receiver**; not the stock-device method |
| [benchmark.py](benchmark.py) | Parameterized comparison harness for SSH, SFTP, and the native TCP probe |
| [vision-netprobe.c](vision-netprobe.c) | Optional interface inspection and a bounded TCP test for an already-jailbroken device |
| [visionOS download example](examples/WiredFileDownload.swift) | Public `URLSessionDownloadTask` integration for your own app |

No media, device credentials, host keys, private application source, or prebuilt jailbreak components are included. Code and UI strings are in English. Documentation defaults to English, with Simplified Chinese available through the language links at the top of each page. Some test filenames deliberately use Unicode to test filename handling.

### Share a folder with any local browser

```sh
python3 vision-stock-transfer.py share "/path/to/shared-folder"
```

Or build the Mac window:

```sh
python3 lan-file-share/build.py
open LANFileShare.app
```

Drag in a folder, copy a link or scan its QR code, then browse and download from another device. The folder mode listens on local interfaces and is **read-only, plain HTTP, and not password-protected**. Choose a folder intended for sharing on your network. To use Thunderbolt specifically, open its displayed address.

![English Mac folder-sharing window with synthetic sample files](assets/mac-app-demo.png)

The screenshot uses a synthetic library and loopback URL. [Desktop browser](assets/browser-demo.png) and [compact browser](assets/browser-compact-demo.png) examples illustrate the utility; they are not device-performance evidence.

## Evidence and documentation

- [Investigation history](docs/RESEARCH.md): the steps, failed approaches, and interpretation.
- [Measurement methodology](docs/METHODOLOGY.md): timing, units, provenance, and missing controls.
- [All measurements](data/measurements.csv): machine-readable values with explicit boundaries.
- [Redacted browser events](data/browser-events.redacted.jsonl): retained machine-readable stock-device events.
- [Redacted Thunderbolt output](data/stock-thunderbolt.redacted.txt) and [setup metadata](data/setup.json).
- [App integration](docs/APP_INTEGRATION.md): local networking, discovery, and streaming downloads.
- [Replication template](docs/REPLICATION_TEMPLATE.md).
- [Publishing notes](PUBLISHING.md).

## Scope

This is an exploratory report from one owner-identified first-generation strap, one Mac, and two headsets. Accessory identity was supplied by the owner; an independent accessory-ID dump or photograph is not included. The exact cable model and length were not recorded. Behavior on other visionOS versions, straps, or Macs is unverified.

There is no evidence here of an intentional software rate limiter, its purpose, or a universal unlock procedure. The result concerns **Thunderbolt IP networking**, not arbitrary PCIe, display, storage, or filesystem privileges.

Thunderbolt capability in the original strap was discussed publicly in 2024. This repository adds measurements and a reproducible stock-browser workflow; it does not claim to be the first discovery of that hardware capability. See [prior work](docs/REFERENCES.md).

## Requirements and checks

- Python 3.11+ for the complete Python toolset; standard library only.
- macOS for inspection and the native window. Building the window requires Xcode or its Command Line Tools; it uses the machine's existing Python 3 at runtime.
- A browser on the receiving device. The optional C/SSH tools have separate requirements described in the reproduction guide.

```sh
python3 lan-file-share/tests/test_server.py
python3 tests/test_stock_server.py
python3 scripts/validate_publication.py
```

Publication checks passed: **13 HTTP tests and 16 native-window/browser checks**, plus source syntax and build checks. [Validation details](data/tool-validation.json) distinguish these local functional checks from the original hardware experiments. The English sources are parameterized publication adaptations; the SSH comparison modes were not rerun on a headset during packaging.

The code is published under the [MIT License](LICENSE).
