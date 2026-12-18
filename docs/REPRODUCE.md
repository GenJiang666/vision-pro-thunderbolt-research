# Reproduce the workflow

**English** | [简体中文](REPRODUCE.zh-CN.md)

## Stock Vision Pro: start here

1. Connect your own Vision Pro and Developer Strap to the Mac using a cable capable of the required connection. Unlock the headset and complete ordinary accessory/trust prompts if shown.
2. Inspect the **Thunderbolt/USB4** section, not just the USB section:

   ```sh
   system_profiler SPThunderboltDataType
   ioreg -r -c AppleThunderboltIPConnection -l -w 0
   ifconfig -a
   ```

3. Look for a connected device and an **Internet Protocol** service. Identify the active Thunderbolt network interface or bridge and its IPv4 address. Names such as `bridge0` and `en3` are observations from one Mac, not constants for every machine.
4. If there is no IP service or no active Thunderbolt network interface, stop short of claiming this procedure enables one. Check normal macOS Network settings, the cable, and your exact hardware/OS combination. This repository contains no driver-enabling or firmware-patching procedure.

### Single-file server and short browser test

Choose a file intended for this local transfer:

```sh
python3 vision-stock-transfer.py serve \
  --file "/path/to/test-file.bin" \
  --interface bridge0
```

Alternatively bind the actual Mac Thunderbolt address explicitly. The following address is an **example**, not the original test address:

```sh
python3 vision-stock-transfer.py serve \
  --file "/path/to/test-file.bin" \
  --bind 169.254.10.1
```

Open the printed URL on Vision Pro Safari, click the network test, and retain the resulting `output/browser-events.private.jsonl`. This log and the session URL can contain your own addresses or access token and are ignored by Git. Use the log's byte count and client elapsed time, not an estimate based on the link's reported speed.

The single-file server uses a random URL path and only serves the selected file. It is plain HTTP, not an encrypted or authenticated Internet file-hosting service. Its default runtime is one hour; use `--duration` to change that or Ctrl+C to stop.

### Prove the path

Read the peer address from the server log, then run:

```sh
route -n get HEADSET_THUNDERBOLT_IPV4
netstat -ibn -I YOUR_THUNDERBOLT_BRIDGE
```

Confirm the selected interface and traffic counters. Two interfaces may both use `169.254/16`; an address prefix alone does not distinguish Thunderbolt from USB NCM. Do not substitute the headset's Wi-Fi address for the Thunderbolt peer.

### Check a real download separately

Click **Download the file**. Record source size, server elapsed time, client completion time where available, and a destination checksum if you can independently obtain one. Keep server-send, browser-receive, application-download, hash, and disk-sync durations separate.

For longer receive-only tests, the server endpoint accepts `bench?bytes=...` up to 256 MiB, but the supplied page validates its standard **128 MiB** run. If you change its workload, update the expected byte count and clearly label it as a new experiment rather than the published run.

## Generic folder sharing

```sh
python3 vision-stock-transfer.py share "/path/to/folder"
```

This folder mode listens on local interfaces and lists their URLs. Use the Thunderbolt URL when testing that path. The browser can enter subdirectories, search the current directory, and download individual files. Folder mode is read-only and has no password; anyone who can reach the server can browse the selected folder.

The optional native window is documented in [lan-file-share/README.md](../lan-file-share/README.md).

## Optional SSH comparison: separate environment

This section requires **existing authorized SSH access** to your receiver. It was used on an already-jailbroken headset; it is not required for, or a way to obtain, the stock-device result.

Verify the device identity using your normal SSH host-key process. No credentials or keys are bundled. The uploader prompts through SSH and writes no password to disk.

```sh
python3 vision-upload.py "/path/to/test-file.bin" "/existing/receiver/directory/test-file.bin" \
  --host HEADSET_THUNDERBOLT_IPV4 --verify
```

Use an existing writable destination directory. This helper expects receiver GNU `dd`, `wc`, `ln`, `rm`, and, with `--verify`, `sha256sum`. It refuses to overwrite a destination. The standard Media-directory fallback exists only for an isolated jailbreak filesystem view; it does not grant access on stock visionOS.

To compare the original memory/SFTP-style experiments, use [benchmark.py](../benchmark.py). Create distinct control sockets for different ciphers so one already-established connection does not silently defeat a `-c` comparison:

```sh
python3 benchmark.py connect --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-default.sock
python3 benchmark.py ssh --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-default.sock --mib 512

python3 benchmark.py connect --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --cipher aes128-gcm@openssh.com
python3 benchmark.py file --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --file "/path/to/test-file.bin" --mib 1024
python3 benchmark.py scp --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --file "/path/to/test-file.bin" --mib 1024
```

The `file` and `scp` harness modes create bounded sample files under local `output/` and a dedicated receiver `/var/tmp/vision-tb-bench` directory. They are not a replacement for timing a full real dataset. Local/remote sample cleanup is described by `benchmark.py --help`; no device reboot or system patch is performed.

### Optional native TCP probe

For an already-jailbroken device with an existing signing/launch environment:

```sh
xcrun --sdk iphoneos clang -target arm64-apple-ios16.0 \
  -isysroot "$(xcrun --sdk iphoneos --show-sdk-path)" \
  -O2 -Wall -Wextra vision-netprobe.c -o vision-netprobe
```

The original probe was compiled for iOS and run using the existing jailbreak environment, so this recipe is not a stock visionOS app deployment method. A normal visionOS application uses the public networking APIs described in [APP_INTEGRATION.md](APP_INTEGRATION.md).

After establishing a control connection to your authorized receiver, `benchmark.py setup` uploads the probe to the dedicated temporary directory and invokes the receiver's existing `ldid`. `benchmark.py tcp` performs the bounded test. The TCP test automatically exits after a time limit and accepts only one connection. Protect the chosen test address/port as you would any temporary local service.

## Publish a replication

Use [REPLICATION_TEMPLATE.md](REPLICATION_TEMPLATE.md). Record unsuccessful attempts as well as successful ones. Inspect and redact machine-specific output before sharing it; the public repository includes selected redacted evidence rather than full raw system dumps.
