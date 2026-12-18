# LAN File Share：局域网文件共享

[English](README.md) | **简体中文**

一个用于共享已有目录的 Mac 原生窗口和 Python HTTP 服务器。将目录拖入窗口后，就能通过局域网浏览器进入其子目录并下载文件。工具直接读取原位置的文件内容，不会先导入或复制一份。

## 运行

在仓库根目录执行：

```sh
python3 lan-file-share/build.py
open LANFileShare.app
```

选择或拖入目录。窗口会显示可用的本地网络链接、可切换的二维码、复制操作、下载统计，以及停止/重新开始共享的控件。关闭窗口会停止服务器。

构建使用 Xcode Command Line Tools、SwiftUI/AppKit 和当前 Mac 的处理器架构，最低部署目标为 macOS 13。应用运行时检查常见 Homebrew 及系统路径，使用已经安装的 Python 3，不捆绑 Python 运行时。本地 ad-hoc 签名用于开发，不等于经过公证的分发版本。

![Mac 目录共享窗口（英文界面）](../assets/mac-app-demo.png)

使用虚构文件的示例截图：[桌面浏览器](../assets/browser-demo.png)及[窄屏浏览器](../assets/browser-compact-demo.png)。截图中的回环 URL 用于本地测试，其他设备需要使用应用显示的可达网络 URL。

## 命令行

```sh
python3 vision-stock-transfer.py share "/path/to/folder"
```

默认端口为 8765。如果该端口已被占用，原生窗口会自动选择可用端口，请始终使用窗口显示的 URL。需要指定地址和端口时：

```sh
python3 vision-stock-transfer.py share "/path/to/folder" --bind 169.254.10.1 --port 9000
```

以上地址只是示例，请替换为自己实际可达的地址。

## 功能与范围

- 目录导航、面包屑、当前目录内的文件名搜索、大小及修改时间。
- 适配桌面和窄屏浏览器的布局。
- GET/HEAD、单个 HTTP 字节范围、ETag、Last-Modified 和 If-Range。
- 超过 4 GB 的文件偏移及多个客户端并发下载。
- 使用相对目录文件描述符及 `O_NOFOLLOW` 进行路径访问，只提供普通文件和目录，省略符号链接和特殊文件。
- 只读明文 HTTP，不提供远端上传、编辑、删除、密码或互联网托管功能。

能访问目录服务器的人，可以浏览选中目录内的普通文件，包括普通隐藏文件。单文件研究服务器使用另一套随机路径流程。请选择适合本地共享的目录，使用结束后停止服务。

通用目录工具监听本机网络接口。切换二维码是在选择分享哪个 URL，并不能决定以后每个客户端的操作系统路由。进行雷电实验时，使用雷电 URL，并检查对端路由。

## 检查

```sh
python3 lan-file-share/tests/test_server.py
python3 lan-file-share/build.py --checks
python3 scripts/make_demo.py "/tmp/vp-thunderbolt-demo/Sample Library"
lan-file-share/build-cache/desktop-checks \
  "/tmp/vp-thunderbolt-demo/Sample Library" \
  "$PWD/output/ui-verification" \
  "$PWD/vision-stock-transfer.py"
```

界面检查使用虚构文件和只监听回环地址的服务器。程序打开临时窗口，验证目录拖拽及真实 HTTP 下载、浏览器搜索与导航、窄屏布局、停止共享和更换根目录，并在退出前写出截图。这些截图用于展示工具，不是物理设备的性能证据。
