# 第一代 Apple Vision Pro Developer Strap：雷电 IP 传输研究

[English](README.md) | **简体中文**

**本实验使用的是最初的第一代 Apple Vision Pro Developer Strap（开发者套件），不是第二代套件。** 配件代际由设备所有者确认。在一台运行 visionOS 26.5、未越狱的 M2 款 Vision Pro 上，该套件提供了可用的 Thunderbolt IP 连接。一次短时网络测试中，Safari 接收 128 MiB 数据的速度约为 **9.10 Gbps**。

本仓库记录实验过程，并提供用于复现的工具。连接本身已由系统提供；实验没有修改固件、修补驱动或进行系统级解锁。

![测试结果及测量口径（英文图）](assets/results-card.svg)

## 测试结果与测量口径

| 环境 | 操作 | 数据量 | 时间 | 实测速率 | 能说明什么 |
| --- | --- | ---: | ---: | ---: | --- |
| **原厂 visionOS 26.5** | Safari 通过 HTTP 接收并丢弃数据 | 128 MiB | 0.118 秒 | **9.10 Gbps / 1,137 MB/s** | 短时浏览器接收吞吐量；没有磁盘写入 |
| **原厂 visionOS 26.5** | 完整文件 HTTP 发送 | 75.38 GB | 220.125 秒 | **342 MB/s / 2.74 Gbps** | 服务端发送计时；没有客户端校验和或磁盘同步证据 |
| **另一台已越狱的 visionOS 1.0 设备** | AES-128-GCM SSH 文件写入，接收端执行 `fsync` | 75.38 GB | 70.776 秒 | **1,065 MB/s / 8.52 Gbps** | 接收端写入计时；另行检查了 SHA-256 一致性 |

**不能把这些结果合并为“未越狱 visionOS 可持续以 1 GB/s 写盘”的结论。** 它们来自不同环境，测量范围也不同。macOS 显示的 20 Gb/s 是协商链路速率，不是实测文件复制速度。

核心观察是：**同一套连接中，报告为 480 Mbps 的 USB 2.0 设备，可以与另一条可用的 Thunderbolt IP 服务同时存在。** 使用其中一种服务的工具，不一定会使用另一种服务。

## 工作原理

```mermaid
flowchart LR
    F[Mac 上的文件] --> H[绑定雷电地址的 HTTP 服务器]
    H --> T[Thunderbolt IP / TCP]
    T --> S[原厂 visionOS 上的 Safari]
    S --> D[浏览器接收测试或普通文件下载]
```

macOS 显示已连接的 `RealityDevice14,1`、20 Gb/s 链路和 **Internet Protocol** 服务。HTTP 服务器监听 Mac 的雷电 IPv4 地址。请求来自头显的链路本地地址，路由查询选中了 `bridge0`，其中有处于活动状态的雷电端口成员。

Safari 使用普通 HTTP。实验没有修改 Apple 的传输工具，也不能据此判断每一种 Apple 工具实际走哪条通道。

## 复现未越狱设备实验

将头显连接到 Mac，检查链路：

```sh
python3 vision-stock-transfer.py inspect
```

通过以下命令确认 **Device connected**、Thunderbolt 链路及 **Internet Protocol** 服务：

```sh
system_profiler SPThunderboltDataType
ifconfig bridge0
```

选择一个准备共享给已连接设备的文件，启动服务：

```sh
python3 vision-stock-transfer.py serve --file "/path/to/test-file.bin" --interface bridge0
```

在 Vision Pro 的 Safari 中打开终端输出的 URL，点击 **Test a 128 MiB network download**。测试会统计接收字节数、丢弃数据块，并将客户端耗时回传给 Mac。

使用 **Thunderbolt 地址**。接口名和地址因设备而异。受测头显开启了开发者模式，实验通过正常开发工具打开 Safari；没有记录关闭开发者模式后的独立测试。

路由验证、更大文件的传输，以及可选的 SSH 对比见[复现指南](docs/REPRODUCE.zh-CN.md)。

## 仓库中的工具

| 工具 | 用途 |
| --- | --- |
| [vision-stock-transfer.py](vision-stock-transfer.py) | 链路检查、有数据量上限的浏览器测速、单文件 HTTP 服务 |
| [LAN File Share](lan-file-share/README.zh-CN.md) | Mac 原生拖拽目录共享窗口及浏览器目录界面 |
| [vision-upload.py](vision-upload.py) | 向**已经具备 SSH 访问能力的接收端**进行流式上传；不是未越狱设备实验的方法 |
| [benchmark.py](benchmark.py) | SSH、SFTP 和原生 TCP 探针的参数化对比工具 |
| [vision-netprobe.c](vision-netprobe.c) | 用于已越狱设备的可选接口检查和有数据量上限的 TCP 测试 |
| [visionOS 下载示例](examples/WiredFileDownload.swift) | 在自己的应用中使用公开 `URLSessionDownloadTask` API |

仓库不包含媒体、设备凭据、主机密钥、私有应用源码或预编译越狱组件。代码及工具界面使用英文，文档默认英文，可切换为简体中文。部分测试文件名有意使用 Unicode，以验证文件名处理。

### 通过局域网浏览器共享目录

```sh
python3 vision-stock-transfer.py share "/path/to/shared-folder"
```

也可以构建 Mac 窗口：

```sh
python3 lan-file-share/build.py
open LANFileShare.app
```

拖入目录，复制链接或扫描二维码，即可在另一台设备上浏览、下载。目录共享模式监听本机网络接口，采用**只读、无密码的明文 HTTP**。请选择适合在当前网络中共享的目录。要使用雷电通道，打开界面显示的雷电地址。

![使用虚构示例文件的英文 Mac 目录共享窗口](assets/mac-app-demo.png)

截图使用虚构文件库和回环地址。[桌面浏览器](assets/browser-demo.png)及[窄屏浏览器](assets/browser-compact-demo.png)截图用于展示工具，不是设备性能证据。

## 证据与文档

- [研究过程](docs/RESEARCH.zh-CN.md)：调查步骤、失败尝试和结果解读。
- [测量方法](docs/METHODOLOGY.zh-CN.md)：计时、单位、数据来源和缺失的控制条件。
- [全部测量数据](data/measurements.csv)：包含明确测量范围的机器可读数据。
- [脱敏浏览器事件](data/browser-events.redacted.jsonl)：保留的未越狱设备原始事件数据。
- [脱敏 Thunderbolt 输出](data/stock-thunderbolt.redacted.txt)及[实验配置](data/setup.json)。
- [应用集成](docs/APP_INTEGRATION.zh-CN.md)：本地网络、服务发现和流式下载。
- [复现实验报告模板](docs/REPLICATION_TEMPLATE.zh-CN.md)。
- [发布说明](PUBLISHING.zh-CN.md)。

## 适用范围

这是针对一套由所有者确认为第一代的套件、一台 Mac 和两台头显进行的探索性研究。配件身份由所有者提供，仓库未附独立配件标识导出记录或照片。没有记录线缆的准确型号和长度。其他 visionOS 版本、套件或 Mac 上的表现尚未验证。

本研究没有证明存在刻意的软件限速器、其用途或通用解锁方法。结果涉及 **Thunderbolt IP 网络**，不代表获得任意 PCIe、显示、存储或文件系统权限。

第一代套件的 Thunderbolt 能力在 2024 年已有公开讨论。本仓库补充了测量数据和可复现的未越狱浏览器流程，不主张首次发现该硬件能力。参见[已有研究](docs/REFERENCES.zh-CN.md)。

## 环境要求与检查

- 完整 Python 工具集要求 Python 3.11+，仅使用标准库。
- 链路检查和原生窗口需要 macOS。构建窗口需要 Xcode 或其 Command Line Tools；应用运行时使用本机已有的 Python 3。
- 接收设备需要浏览器。可选 C/SSH 工具的额外要求见复现指南。

```sh
python3 lan-file-share/tests/test_server.py
python3 tests/test_stock_server.py
python3 scripts/validate_publication.py
```

发布准备期间已通过 **13 项 HTTP 测试、16 项原生窗口/浏览器检查**，以及源码语法和构建检查。[验证详情](data/tool-validation.json)区分了本地功能检查与原始硬件实验。英文源码是面向发布的参数化改写版本，打包期间没有在头显上重新执行 SSH 对比模式。

代码采用 [MIT 许可证](LICENSE)。
