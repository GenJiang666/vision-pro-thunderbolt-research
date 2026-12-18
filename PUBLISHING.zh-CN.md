# 发布本仓库

[English](PUBLISHING.md) | **简体中文**

当前目录是独立源码包。请将本目录内容作为新 GitHub 仓库的根目录，外围研究工作区不属于本次发布内容。

## 准备 GitHub 仓库

建议名称：`vision-pro-thunderbolt-research`。

建议使用的英文仓库描述：

> First-generation Apple Vision Pro Developer Strap: Thunderbolt IP transfers tested on an M2 Vision Pro with stock visionOS, plus measurements, reproducible tools, and a Mac folder-sharing utility.

建议主题：`vision-pro`、`visionos`、`thunderbolt`、`networking`、`file-transfer`、`macos`、`python`、`swiftui`。

源码采用 MIT 许可证。发布包包含筛选后的脱敏证据，不含原始设备导出、凭据、主机密钥、私有媒体或应用业务代码。运行日志和原生构建产物已由 Git 忽略。请在发布自己新增的文件前检查其内容。

在仓库根目录执行已记录的检查：

```sh
python3 lan-file-share/tests/test_server.py
python3 tests/test_stock_server.py
python3 scripts/validate_publication.py
```

如需使用 GitHub CLI 初始化并发布，先确定 GitHub 用户/组织和仓库名，再**在本目录的一份独立副本内**执行：

```sh
git init -b main
git add .
git commit -m "Publish Vision Pro Thunderbolt IP case study and tools"
gh repo create YOUR-HANDLE/vision-pro-thunderbolt-research --public --source=. --remote=origin --push
```

也可以在 GitHub 网页中创建仓库，然后上传本目录内的文件。请保留目录结构，确保图片和文档相对链接可用。

## 分享研究

1. 使用已发布的仓库 URL，明确写出最初的第一代 Developer Strap，以及受测的 M2 款 Vision Pro。
2. 数字旁保留测量口径：未越狱设备的 9.1 Gbps 来自短时接收并丢弃数据测试；342 MB/s 的长文件传输来自服务端计时。
3. 附上[结果图](assets/results-card.png)。它是摘要图，不是截图或新增测量。替代文本也应保留上述测量口径。
4. 遵守目标社区关于项目链接和自我推广的规则。发布到 X 时，参阅其[帖子长度规则](https://help.x.com/en/using-x/how-to-post)及[链接长度规则](https://help.x.com/en/using-x/how-to-post-a-link)。

独立复现报告可使用[复现实验模板](docs/REPLICATION_TEMPLATE.zh-CN.md)，记录准确硬件、线缆、操作系统构建号、路由、负载、计时范围和验证方法。

## 生成源码归档

```sh
python3 scripts/package_source.py --output ../vision-pro-thunderbolt-research.zip
```

归档使用明确的源码文件白名单，包含中英文文档，排除生成的应用、缓存、运行日志、验证输出和媒体。本地构建的原生应用使用 ad-hoc 签名，依赖已安装的 Python 3，并非经过公证的独立发行版。
