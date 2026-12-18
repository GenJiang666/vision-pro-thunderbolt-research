# Use the connection in your own visionOS app

**English** | [简体中文](APP_INTEGRATION.zh-CN.md)

The tested high-speed path is an ordinary IP network. A visionOS app can use `URLSession` or Network framework against an existing reachable endpoint; it does not need a Thunderbolt-specific data-transfer API or a jailbreak just to send HTTP over that path.

## Discover the correct server

Avoid scanning only a Wi-Fi `/24`: the Mac and headset may have link-local addresses in different third octets of `169.254.0.0/16`. Blindly scanning that entire `/16` is unnecessary.

Have the Mac publish a known Bonjour service with the actual Thunderbolt IPv4 address and HTTP port in its TXT record. Browse that service using `NWBrowser` with `.bonjourWithTXTRecord`, validate the advertised fields, and try that endpoint before falling back to the existing LAN mechanism. Validate the service's manifest and file identifiers before starting transfers.

Do not treat every link-local or wired interface as Thunderbolt. A USB NCM interface can have a link-local address too. Identify the Mac's actual Thunderbolt bridge/ports from system network configuration, and advertise only those addresses. If a service gives you a generic `.local` hostname, verify which address/path the subsequent transfer actually uses.

The generic directory-sharing utility does not implement this application-specific manifest/discovery protocol. It provides explicit URLs and normal file browsing. You can add discovery to your own server without replacing the underlying download pipeline.

## Download to a file

[WiredFileDownload.swift](../examples/WiredFileDownload.swift) is a small public-API example using a `URLSessionDownloadTask`. It moves the temporary download into a destination in the app's own container before the download callback returns. It does not load an entire video into a `Data` object.

For production use, integrate it with your existing progress, cancellation, resume-data journal, free-space checks, and content verification. Background download scheduling belongs to the system; being on a fast link does not guarantee an always-running app or fixed write speed. [Apple's download-task documentation](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask) describes file-backed downloads and delegate handling.

## Local network access and HTTP configuration

Add a meaningful `NSLocalNetworkUsageDescription`. If you browse or publish a particular Bonjour service, list its type in `NSBonjourServices`. Ordinary unicast networking and Bonjour have different permission details from arbitrary multicast. Safari/WebKit also have local-network privacy behavior that can differ from your app. Consult [Apple TN3179](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy).

ATS is a separate configuration layer. For a local HTTP development server, use an appropriate local-network or endpoint-specific exception, or use HTTPS. Do not infer that an IP literal automatically bypasses ATS on current systems. Apple's [NSAllowsLocalNetworking](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsallowslocalnetworking) and [NSExceptionDomains](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsexceptiondomains) describe the relevant current behavior.

These are normal app configuration steps. They do not create a missing Thunderbolt IP service, grant arbitrary filesystem access, or make another app's transfers change paths.

## Validation boundary

The original application integration passed a visionOS build and a local native Swift discovery-to-download check. A sustained real-device measurement inside that updated app was not recorded. The stock Safari burst result is not a promise of the same rate for background downloads, file hashing, or storage writes.
