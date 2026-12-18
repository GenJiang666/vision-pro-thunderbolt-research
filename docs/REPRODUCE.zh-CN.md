# 复现指南

[English](REPRODUCE.md) | **简体中文**

## 从未越狱 Vision Pro 开始

1. 使用具备相应连接能力的线缆，将自己的 Vision Pro 和 Developer Strap 连接到 Mac。解锁头显，按提示完成正常的配件连接或信任确认。
2. 检查 **Thunderbolt/USB4** 部分：

   ```sh
   system_profiler SPThunderboltDataType
   ioreg -r -c AppleThunderboltIPConnection -l -w 0
   ifconfig -a
   ```

3. 查找已连接设备和 **Internet Protocol** 服务，确认活动的雷电网络接口或网桥及其 IPv4 地址。`bridge0`、`en3` 等名称来自一台受测 Mac，不是所有机器的固定值。
4. 如果没有 IP 服务或活动的雷电网络接口，不能声称此流程可以将其开启。请检查正常的 macOS 网络设置、线缆及准确的硬件/系统组合。本仓库没有启用驱动或修补固件的步骤。

### 单文件服务与短时浏览器测速

选择准备用于本次本地传输的文件：

```sh
python3 vision-stock-transfer.py serve \
  --file "/path/to/test-file.bin" \
  --interface bridge0
```

也可以直接绑定 Mac 的真实雷电地址。下面的地址只是**示例**，不是原始实验地址：

```sh
python3 vision-stock-transfer.py serve \
  --file "/path/to/test-file.bin" \
  --bind 169.254.10.1
```

在 Vision Pro 的 Safari 中打开终端输出的 URL，点击网络测速按钮，保留生成的 `output/browser-events.private.jsonl`。日志和会话 URL 可能包含自己的地址或访问令牌，已设置为由 Git 忽略。使用日志中的字节数和客户端耗时计算速率，不要根据报告的链路速度估算。

单文件服务器使用随机 URL 路径，只提供选中的文件。它使用明文 HTTP，不是带加密或身份认证的互联网文件托管服务。默认运行一小时，可用 `--duration` 修改，或按 Ctrl+C 停止。

### 验证真实通道

从服务端日志读取对端地址，再执行：

```sh
route -n get HEADSET_THUNDERBOLT_IPV4
netstat -ibn -I YOUR_THUNDERBOLT_BRIDGE
```

将占位符替换为自己的头显雷电 IPv4 地址及网桥名称，确认所选接口和流量计数。两个接口可能同时使用 `169.254/16` 地址，仅凭地址前缀不能区分 Thunderbolt 和 USB NCM。不要将头显的 Wi-Fi 地址当作雷电对端地址。

### 单独检查真实文件下载

点击 **Download the file**，记录源文件大小、服务端耗时、能够获取的客户端完成时间，以及可独立计算时的目标文件校验和。分别记录服务端发送、浏览器接收、应用下载、哈希计算和磁盘同步的耗时。

如需更大的纯接收负载，服务端 `bench?bytes=...` 接口最多接受 256 MiB，但附带页面校验的是标准 **128 MiB** 测试。修改负载后，应同步修改预期字节数，并明确将其标为新实验，而不是已经发表的那次结果。

## 通用目录共享

```sh
python3 vision-stock-transfer.py share "/path/to/folder"
```

该模式监听本机网络接口，并列出各地址的 URL。测试雷电通道时使用雷电 URL。浏览器支持进入子目录、搜索当前目录以及下载单个文件。目录模式只读且没有密码；能访问服务器的人都可以浏览选中的目录。

可选原生窗口的说明见 [LAN File Share](../lan-file-share/README.zh-CN.md)。

## 可选 SSH 对比：独立环境

本节要求接收端**已经具有经授权的 SSH 访问能力**。原实验在已经越狱的头显上使用它；未越狱设备的结果既不要求使用 SSH，也不是通过本节步骤获得的。

按照正常 SSH 主机密钥验证流程确认设备身份。仓库不附带凭据或密钥。上传工具通过 SSH 提示输入凭据，不把密码写入磁盘。

```sh
python3 vision-upload.py "/path/to/test-file.bin" "/existing/receiver/directory/test-file.bin" \
  --host HEADSET_THUNDERBOLT_IPV4 --verify
```

使用已存在且可写的目标目录。接收端需要 GNU `dd`、`wc`、`ln`、`rm`；启用 `--verify` 时还需要 `sha256sum`。工具拒绝覆盖已有目标。标准 Media 目录的路径回退只针对隔离的越狱文件系统视图，不会在原厂 visionOS 上授予访问权限。

使用 [benchmark.py](../benchmark.py) 对比原来的内存流式传输或 SFTP 类实验。比较不同加密算法时，为它们分别创建控制套接字，避免复用已建立的连接，使 `-c` 对比实际没有生效：

```sh
python3 benchmark.py connect --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-default.sock
python3 benchmark.py ssh --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-default.sock --mib 512

python3 benchmark.py connect --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --cipher aes128-gcm@openssh.com
python3 benchmark.py file --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --file "/path/to/test-file.bin" --mib 1024
python3 benchmark.py scp --host HEADSET_THUNDERBOLT_IPV4 --control-socket /tmp/vp-aes.sock --file "/path/to/test-file.bin" --mib 1024
```

`file` 和 `scp` 模式在本地 `output/` 与接收端专用 `/var/tmp/vision-tb-bench` 目录中创建限定大小的样本。这不能替代完整真实数据集的计时。样本清理方式见 `benchmark.py --help`；工具不会重启设备或给系统打补丁。

### 可选原生 TCP 探针

对于已经越狱、且已有签名和启动环境的设备：

```sh
xcrun --sdk iphoneos clang -target arm64-apple-ios16.0 \
  -isysroot "$(xcrun --sdk iphoneos --show-sdk-path)" \
  -O2 -Wall -Wextra vision-netprobe.c -o vision-netprobe
```

原始探针针对 iOS 编译，并在既有越狱环境中运行。因此，此命令不是原厂 visionOS 应用部署方法。普通 visionOS 应用使用[应用集成](APP_INTEGRATION.zh-CN.md)中介绍的公开网络 API。

建立到经授权接收端的控制连接后，`benchmark.py setup` 将探针上传到专用临时目录，并调用接收端已有的 `ldid`。`benchmark.py tcp` 执行限定数据量的测试。TCP 测试有自动退出时限，且只接受一个连接。请按临时本地服务的要求管理测试地址和端口的可访问范围。

## 发布复现结果

使用[复现实验报告模板](REPLICATION_TEMPLATE.zh-CN.md)，同时记录成功和失败的尝试。分享前检查并脱敏机器相关输出；本仓库公开的是经过筛选和脱敏的证据，没有附完整原始系统导出。
