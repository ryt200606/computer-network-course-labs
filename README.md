# 计算机网络课程实验

本仓库收录《计算机网络课程实验报告》的源码、部分观测数据和复算脚本。题号与报告目录一致，01–04 为路由与交换，05–14 为协议分析，15–18 为网络开发，19 为 ns-3 无线仿真。

[按题号查阅 19 项实验](course/README.md)　·　[图表与原始记录](delivery/README.md)　·　[复现实验](docs/复现实验.md)　·　[源码导读](docs/README.md)

## 从报告中的三个问题开始

| 问题 | 观测结果 | 数据与方法 |
| --- | --- | --- |
| 实验 06、09、11、12 与综合讨论 · 怎样认出路由器转发的同一个 SYN？ | 两侧第 5 帧的初始序号均为 407005766，源和目的 IP 保持不变，MAC 地址改变，TTL 由 64 减为 63。 | [客户端抓包](network/evidence/netpath/client-path.pcap) · [服务端抓包](network/evidence/netpath/server-path.pcap) · [字段对照](delivery/复核数据/复核结果.json) |
| 实验 17 · 限速翻倍，8 MiB 文件的有效吞吐如何变化？ | 两种服务各做 10 对测量。20 与 10 Mbit/s 同轮吞吐比的中位数分别为 1.9877 和 1.9902。 | [40 次下载](network/evidence/shaping/measurements.jsonl) · [20 对结果](delivery/复核数据/17-限速配对.csv) · [Java 客户端](experiments/java/HttpMeasure.java) |
| 实验 19 · 已经预填 ARP，为什么首包还慢 2.440 ms？ | 在此仿真中，去程与回程合计解释了差值的 99.34%。将两组数据帧固定在同一档后，首包差值的绝对值降至 8 μs。 | [四个时刻](delivery/复核数据/19-首包四时刻.csv) · [固定速率对照](experiments/wireless/rate_control/README.md) · [300 对 Echo](experiments/evidence/wifi-rate-control/packets.csv) |

![首包在应用发送、无线去程、服务端收发和无线回程的时间分布](delivery/复核数据/19-首包RTT分解.png)

## 在本地核对数字

下载仓库并进入根目录。以下三项检查只需 Python 3.11 或更高版本的标准库，无需重新抓包、编译 ns-3 或启动网页。

```sh
git clone https://github.com/ryt200606/computer-network-course-labs.git
cd computer-network-course-labs
python -B tools/make_report_evidence.py --check
python -B experiments/wireless/rate_control/verify.py
python -B -m course.check
```

1. [报告数据复算](tools/make_report_evidence.py)核对实验 05 的时间差、一次跨网段下载、两档限速测量和原两轮无线首包。第 05 项只提供[三个帧号和相对时间](delivery/复核数据/05-HTTP相对时刻.csv)。
2. [固定速率复核](experiments/wireless/rate_control/verify.py)读取 60 组回调和 180 份无线抓包，按业务序号配对，检查 MCS、收发时刻和载荷长度。
3. [逐题回放](course/README.md)检查 19 项公开输入。01–13 使用构造样例说明判读方法，14–18 使用受控实验的公开字段，19 使用仿真回调。课堂截图与原题作答见报告，课程教材和历史抓包未整包公开。

## 打开浏览器工作台

Windows 安装 64 位 Python 3.13（含 `py` 启动器）和 Node.js 22.12 或更高兼容版本（含 npm），在仓库根目录双击 **启动课程工作台.cmd**。首次会安装依赖、构建前端并打开本机页面，需要联网。默认地址为 `http://127.0.0.1:8765`。可以从实验 07 的 IPv4 分片入手，选中一片，查看缺失时对应的字节区间。结束时在启动窗口按 Ctrl+C。[Windows 启动入口](启动课程工作台.cmd) · [Linux 与 WSL 操作步骤](docs/复现实验.md#workbench)

## 仓库目录

| 目录 | 内容 |
| --- | --- |
| [course/](course/README.md) | 题目、公开练习输入、逐题回放与断言 |
| [network/](network/README.md) | 帧与协议解析、Cisco 记录复核、Linux 隔离拓扑、逐次下载记录 |
| [experiments/](experiments/README.md) | Python Web、Java、邮件、Streamlit、ns-3 实现与各自的观测文件 |
| [frontend/](frontend/README.md) · [backend/](backend/README.md) | 学生工作台、教师评阅页面、运行 API、任务队列及证据存取 |
| [delivery/](delivery/README.md) · [tools/](tools/) | 报告插图、图表数据，以及启动、复算和制图脚本 |
| [docs/](docs/README.md) | 源码导读与本机实操指南 |
