# 在自己的 visionOS 应用中使用这条连接

[English](APP_INTEGRATION.md) | **简体中文**

受测的高速通道是普通 IP 网络。visionOS 应用可以通过 `URLSession` 或 Network framework 访问已有、可达的端点；仅仅通过该通道发送 HTTP，不需要专用 Thunderbolt 数据传输 API 或越狱。

## 发现正确的服务器

避免只扫描 Wi-Fi 的 `/24` 子网：Mac 和头显可能使用 `169.254.0.0/16` 中第三段不同的链路本地地址。也不必盲目扫描整个 `/16`。

可以让 Mac 发布约定的 Bonjour 服务，在 TXT 记录中包含真实雷电 IPv4 地址和 HTTP 端口。应用使用 `NWBrowser` 的 `.bonjourWithTXTRecord` 浏览服务，校验公布的字段，优先尝试该端点，再回退到已有局域网机制。开始传输前，应校验服务清单和文件标识。

不要把所有链路本地接口或有线接口都当作 Thunderbolt。USB NCM 接口也可能具有链路本地地址。应根据系统网络配置识别 Mac 的真实雷电网桥/端口，并只发布这些地址。如果服务提供的是通用 `.local` 主机名，还需验证后续传输实际选择了哪个地址和通道。

通用目录共享工具没有实现上述应用专用的服务清单/发现协议，它提供明确的 URL 和普通文件浏览。你可以在自己的服务器中增加服务发现，而无需替换底层下载流程。

## 下载到文件

[WiredFileDownload.swift](../examples/WiredFileDownload.swift) 是一个使用公开 `URLSessionDownloadTask` API 的小示例。它在下载回调返回前，将临时下载文件移动到应用自身容器中的目标路径，不会把整段视频读入一个 `Data` 对象。

生产应用需要结合已有的进度、取消、续传数据记录、可用空间检查及内容校验机制。后台下载由系统调度；高速链路不能保证应用始终运行或固定写入速度。[Apple 下载任务文档](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask)介绍了基于文件的下载及代理回调处理。

## 本地网络权限和 HTTP 配置

添加说明明确的 `NSLocalNetworkUsageDescription`。如果浏览或发布特定 Bonjour 服务，在 `NSBonjourServices` 中列出服务类型。普通单播网络和 Bonjour 的权限细节，与任意组播不同。Safari/WebKit 的本地网络隐私行为也可能与自己的应用不同，参见 [Apple TN3179](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy)。

ATS 是另一层独立配置。对本地 HTTP 开发服务器，应配置适当的本地网络或端点例外，或者使用 HTTPS。不要认为在当前系统上使用 IP 字面量就会自动绕过 ATS。Apple 的 [NSAllowsLocalNetworking](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsallowslocalnetworking) 和 [NSExceptionDomains](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsexceptiondomains) 文档介绍了相关行为。

这些是正常的应用配置步骤，不会创建原本缺失的 Thunderbolt IP 服务、授予任意文件系统权限，或改变其他应用传输所走的通道。

## 已验证到什么程度

原应用集成通过了 visionOS 构建，以及本地原生 Swift 服务发现到下载的检查。没有记录更新后的应用在真实头显上的持续传输测量。未越狱 Safari 的短时结果，不代表后台下载、文件哈希或存储写入都能达到相同速度。
