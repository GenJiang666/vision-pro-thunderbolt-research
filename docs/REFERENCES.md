# Prior work and references

**English** | [简体中文](REFERENCES.zh-CN.md)

## Original Developer Strap hardware observations

Jeff Benjamin, **February 13, 2024**, [The Apple Vision Pro Developer Strap is Thunderbolt capable, not USB 2.0 only](https://9to5mac.com/2024/02/13/the-apple-vision-pro-thunderbolt-developer-strap-usb-2-0-external-drives-displayport-monitors/).

The author inspected the original strap with a Thunderbolt cable and reported Thunderbolt-related system information and registry entries. That predates the present experiments. Suggestions in that article about future software enabling more capability should be read as the author's interpretation, not as an Apple-confirmed unlock procedure. This repository's additional contribution is the recorded stock-browser workflow and its measured results on the reported setup.

## Public Apple networking APIs

- [URLSessionDownloadTask](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask): file-backed download tasks and their delegate lifecycle.
- [TN3179: Understanding local network privacy](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy): local network access and Bonjour configuration.
- [NSAllowsLocalNetworking](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsallowslocalnetworking) and [NSExceptionDomains](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsexceptiondomains): HTTP/ATS configuration on current platforms.

## Social-post length checks

- [X: How to Post](https://help.x.com/en/using-x/how-to-post): standard post length.
- [X: How to post links](https://help.x.com/en/using-x/how-to-post-a-link): URLs count as 23 characters after shortening.

References checked during publication preparation on December 16, 2026. Referenced pages may change independently of the experiment record.
