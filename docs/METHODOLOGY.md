# Measurement methodology and evidence

**English** | [简体中文](METHODOLOGY.zh-CN.md)

## Units

- `MB/s` is decimal: bytes / seconds / 1,000,000.
- `Gbps` is decimal: bytes × 8 / seconds / 1,000,000,000.
- `MiB` and `GiB` are binary, using powers of 1,024.
- A 480 Mbps USB signaling rate is a specification/descriptor value, not a measured file-copy rate. Its payload rate would be lower after overhead.

Recalculate every published data row with:

```sh
python3 scripts/validate_publication.py
```

## Three different boundaries

### Stock browser receive test

The page starts a `performance.now()` timer before `fetch`, reads `ReadableStream` chunks, totals their byte lengths, and stops the timer after EOF. It requires the expected 128 MiB byte count before reporting a result. HTTP compression is not implemented, and both server and client disable caching.

The server repeats a pseudorandom one-MiB block; this is not an all-zero workload. The page discards received chunks rather than writing a file. The result includes browser/HTTP/TCP processing for that short request, but does not include storage writes or a file checksum.

Only one 128 MiB stock-browser sample was retained. Its duration was 118 ms, so it is a burst observation, not a sustained-throughput distribution or a storage benchmark. No confidence interval is claimed. The event log also contains a sender duration of approximately 92 ms; the headline uses the client duration.

### Stock full-file HTTP sender event

The server records time around `socket.sendfile()` and the returned byte count. The later 75.38 GB event spans approximately 220.125 seconds. This is sender-side observation; socket completion does not establish receiver-side disk persistence or an application-level checksum match. No corresponding client completion timer or checksum was retained.

### Jailbroken complete-file SSH write

Receiver GNU `dd` timed its input-to-file operation including `conv=fsync`. The separate SHA-256 check matched. This is a more complete file-write test, but on a different, already-jailbroken headset running visionOS 1.0. `fsync` here means the OS's file-sync semantics; it is not an independent power-loss durability experiment.

Authentication and hashing are outside the `dd` duration. The uploader's broader reported duration was 134.1 seconds, excluding the local pre-transfer hash pass.

## The comparison table

[measurements.csv](../data/measurements.csv) preserves the observed sizes and times for the earlier Wi-Fi, USB NCM, TCP/nc, SSH, and SFTP comparisons. Rows label their environment, timer, and provenance. The small `nc` test's lower rate is not evidence of a lower physical Thunderbolt limit; client implementations can impose their own bottlenecks. That bottleneck was not profiled to a definitive cause.

The default and forced-cipher SSH cases are not a controlled cipher microbenchmark. Payload sizes, protocol implementations, and timer boundaries differ between some rows. Treat the table as an investigation record, not as a ranking that isolates one independent variable in every comparison.

## What is actually retained

| Artifact | Origin | Public treatment |
| --- | --- | --- |
| `data/browser-events.redacted.jsonl` | Original machine-readable server events | Peer address replaced with a role label; numeric values and timestamps retained |
| `data/stock-thunderbolt.redacted.txt` | Original saved system information | Unique identifiers removed; no new link evidence synthesized |
| `data/setup.json` | Selected setup observations and later host metadata | Identifies collection timing, owner reports, and missing fields |
| SSH and early comparison rows in `data/measurements.csv` | Recorded investigation/session values | Transcribed; a complete raw terminal transcript is not included |
| UI screenshots, if generated | Synthetic fixture verification | Tool demonstrations, not screenshots of physical-device benchmarks |

No serial number, ECID, UDID, domain UUID, MAC address, password, SSH host key, temporary access URL token, private media, or private application source is shipped.

The English source files are parameterized publication adaptations, not byte-for-byte copies of the private working scripts. Packaging-day [tool checks](../data/tool-validation.json) use synthetic local fixtures. These checks validate the published utilities; they do not add new headset throughput measurements or a fresh physical-device run of every SSH harness mode.

## Controls and limits

The investigations did not change MTU, routes, firmware, drivers, or system rate settings. Route/interface selection and the active IP service were inspected. The stock file server listened on the observed Thunderbolt address. Existing macOS network-service configuration was already present; this is not a factory-reset Mac experiment.

Accessory generation was owner-reported; independent accessory identity evidence is absent. Cable model/length were not recorded. Host model/chip/memory/OS metadata was queried while packaging the report the following day, not captured independently for every original run. The tested stock device had Developer Mode enabled.

There was no multi-unit sample, repeated long-run distribution, thermal/power control, Wi-Fi RF control, Developer-Mode-disabled run, or systematic visionOS version matrix. The numbers do not establish universal compatibility, a firmware unlock, intentional throttling, or an Apple product policy.
