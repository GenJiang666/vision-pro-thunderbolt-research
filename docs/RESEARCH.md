# Investigation notes

**English** | [简体中文](RESEARCH.zh-CN.md)

Experiments: **2026-12-15**. English publication package prepared: **2026-12-16**.

## 1. The original symptom

Large video transfers to a Vision Pro were slow despite a connected Developer Strap. The owner identified the accessory as the original, first-generation Apple Vision Pro Developer Strap, not the second-generation strap. This original accessory is commonly described in public coverage as supporting USB 2.0 transfers at 480 Mbps.

The investigation began with an already-jailbroken Vision Pro. A separate, non-jailbroken headset was connected later. These are separate experiments throughout this report.

## 2. Establish the actual route

The first SSH address was the headset's Wi-Fi address. A Mac route lookup selected `en0`; attaching a cable had not changed the route to that address.

At the same time, system information showed a 20 Gb/s Thunderbolt connection and an Internet Protocol service. A USB networking interface was also present. Interface inspection identified three usable paths: Wi-Fi, USB NCM networking, and Thunderbolt IP.

Both Thunderbolt and USB interfaces used self-assigned IPv4 addresses in `169.254.0.0/16`. That shared prefix is not enough to identify the physical path. The Thunderbolt peer's route selected `bridge0`, whose active member was the corresponding Thunderbolt port.

## 3. Compare paths and transfer implementations

Small bounded TCP and SSH tests established that the Thunderbolt path could exceed the USB 2.0 signaling rate. These tests were not all equally efficient: the `nc`-based sender, SSH, SFTP, and direct file streaming have different client and protocol overheads.

The default SSH client preference list placed ChaCha20-Poly1305 before AES-GCM. Forcing AES-128-GCM improved throughput in the observed comparisons. A complete negotiated-default-cipher handshake transcript was not preserved, so the data calls that case **default SSH**, rather than claiming definitive proof of its negotiated cipher.

SFTP with a 256 KiB data buffer failed with `Outbound message too long 262169`. A 128 KiB buffer worked but did not improve the sample result. Legacy SCP was close to AES-GCM SFTP for the tested 1 GiB sample. Direct SSH streaming to `dd` was faster in this environment.

The complete measurement table, including slower and unsuccessful approaches, is described in [METHODOLOGY.md](METHODOLOGY.md) and [measurements.csv](../data/measurements.csv). The failed 256 KiB attempt has no throughput result and is not represented as a successful CSV measurement.

## 4. Fix a destination-path mistake

The first generic upload example assumed `/var/mobile/Media` existed inside the SSH environment. It did not. The jailbreak used an isolated filesystem view; the actual system media directory was exposed through `/rootfs/private/var/mobile/Media`.

The uploader was corrected to validate the destination parent before writing and, only for the standard Media path when its parent is missing, use an existing corresponding `/rootfs` path. It writes to a unique temporary file, checks its length, optionally checks SHA-256, then creates the final filename without overwriting an existing destination.

This filesystem handling is specific to the optional SSH environment. It is not part of the stock-browser workflow.

## 5. Complete-file SSH result on the jailbroken device

A private 75,382,043,510-byte video was uploaded with AES-128-GCM and SSH compression disabled. Receiver `dd` reported **70.7763 seconds**, approximately **1,065.07 MB/s**, including `conv=fsync`. A separate remote SHA-256 calculation matched the local digest.

The enclosing uploader reported **134.1 seconds**, including authentication and remote verification but excluding the prior local hash calculation. The 70.8-second value is not a claim about the entire verified workflow's wall time.

The source media and its identifying filename/digest are not included in the public package. This result belongs to the already-jailbroken visionOS 1.0 device.

## 6. Test a separate stock device

The owner connected a different Vision Pro using the same reported first-generation strap. Normal development services queried **visionOS 26.5, build 23O471**, on `RealityDevice14,1`. The owner reported it as non-jailbroken and confirmed that the tested headset was the M2 model. Developer Mode was enabled.

Before any device-side modification, the Mac again showed:

- A connected Thunderbolt device, reporting 20 Gb/s.
- An Internet Protocol service.
- A live Thunderbolt IP connection and active `bridge0`.
- A USB device simultaneously reporting `UsbLinkSpeed = 480000000`.

A Mac HTTP server was bound to the Thunderbolt address. Safari was opened using the paired development service; no app installation or SSH access to the stock headset was used. The owner clicked the browser test button.

Safari counted **134,217,728 bytes in 0.118 seconds** using `performance.now()`, approximately **9.10 Gbps**. The data was discarded after receipt. The server observed the headset's Thunderbolt peer address; a route lookup selected `bridge0`.

This established that a working high-speed IP path was already available on the tested stock setup. No attempt to disable Developer Mode and repeat the test was recorded.

## 7. A later full-file HTTP event

The retained event file also contains a later `file_sent` event for **75,382,043,510 bytes** with **220.12454204200185 seconds** of server-side elapsed time, approximately **342.45 MB/s / 2.74 Gbps**. It was associated with the same stock headset peer.

This event appeared after the short browser experiment. It is evidence of a complete server send, not a receiver checksum, client-side completion timer, or receiver `fsync` test. Including it is important: the short 9.1 Gbps burst should not be presented as a sustained large-file storage rate.

## 8. Turn the path into useful tools

The browser workflow became a generic folder-sharing utility: a native Mac drag-and-drop window starts a read-only HTTP server, exposes local URLs and QR codes, and allows directory navigation and downloads. The optional single-file server retains the original browser benchmark.

A separate application integration exposed a discovery issue: an existing scanner considered only private IPv4 `/24` subnets. That misses link-local Thunderbolt peers in different third octets of the `/16`. The integration used Bonjour to advertise the actual Mac Thunderbolt address and port, tried that endpoint first, then retained the original LAN fallback. A native Swift client completed a local discovery-to-download check, and a visionOS build passed. An updated headset app's sustained download performance was not measured.

Commercial application source and service endpoints are not included. [APP_INTEGRATION.md](APP_INTEGRATION.md) provides the generic approach and public-API sample.

## Interpretation

The strongest supported conclusion is that this reported first-generation strap and stock visionOS 26.5 setup exposed a usable Thunderbolt IP path above USB 2.0 speed. The observed capability does not depend on the investigation introducing a firmware or kernel patch.

The experiments do not determine why a particular Apple transfer service chooses its path, whether any version contains a deliberate policy restriction, or how all first-generation straps behave. Earlier public reporting already identified Thunderbolt capability in the original hardware; [REFERENCES.md](REFERENCES.md) distinguishes that prior observation from the measurements here.
