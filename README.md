# 计算机网络课程实验

**[实验报告 PDF（44 页）](docs/report.pdf)　·　[在线阅读全文](docs/report.md)　·　[19 项实验与源码](course/README.md)　·　[图表与实测记录](delivery/README.md)**

提交版的 27 处源码与数据引用固定在[原始实验版本 8127910](https://github.com/ryt200606/computer-network-course-labs/tree/81279105f65cbd6d6edf0d99a78f360a3a66a054)。本页和公开报告链接到当前版本，沿用相同的实验编号、原始数据与页码。

同一个 HTTP 请求，从发出 GET 到看见状态行用了 **4.176 ms**，到收齐 89 B 正文用了 **52.930 ms**。两种读数都来自同一条 TCP 流。打开[实验 05 的逐帧记录](delivery/frames/05.csv)，对比第 4、6、8 帧，即可看到两个计时终点的区别。

## 按报告查实验

| 部分 | 题号与正文 | 可以核对的问题 | 依据 |
|---|---|---|---|
| 路由器与交换机 | [01–04](docs/report.md#lab-01) · 第 5–14 页 | 四种路由配置均收到 40/40 个应答，RouterA 各次匹配了哪种路由？ | [三台设备的选路记录](docs/report.md#lab-03) · [判读代码](network/review.py#L57) |
| Wireshark 协议分析 | [05–14](docs/report.md#lab-05) · 第 15–30 页 | 同样传输 5,000 B，TCP 多出的 708 B 分别用在哪里？ | [六项实验的 51 帧摘录](delivery/frames/README.md) · [字节分解](docs/report.md#lab-10) |
| 网络开发 | [15–18](docs/report.md#lab-15) · 第 31–39 页 | 同一份 8 MiB 文件，限速从 10 提至 20 Mbit/s 后有效吞吐量如何变化？ | [40 次下载](network/evidence/shaping/measurements.jsonl) · [20 对结果](delivery/复核数据/17-限速配对.csv) |
| ns-3 无线仿真 | [19](docs/report.md#lab-19) · 第 40–43 页 | 两组都已有 ARP 记录，首包往返时间为什么仍差 2.440 ms？ | [分段时刻](delivery/复核数据/19-首包四时刻.csv) · [固定速率对照](experiments/wireless/rate_control/README.md) |
| 综合讨论 | [第 44 页](docs/report.md#discussion) | 怎样确认路由器两侧看到的是同一个 SYN？ | [客户端抓包](network/evidence/netpath/client-path.pcap) · [服务端抓包](network/evidence/netpath/server-path.pcap) · [客户端日志](network/evidence/netpath/java.json) |

## 无线首包的 2.440 ms 差值

![图 19-4　首包往返时间分解，单位为毫秒](docs/figures/fig-19-4.png)

同一组三节点仿真中，仅预填 ARP 时首包 RTT 为 2.920 ms，先交换 UDP 时为 0.480 ms。去程和回程各相差 1.212 ms，合计占总差值的 99.34%。固定 HtMcs0 或 HtMcs7 后，配对差值分别缩至 +8 μs 和 −8 μs。固定速率时也更换了速率管理器，结果仅适用于这组仿真条件。[图 19-4 与分析](docs/report.md#fig-19-4) · [300 对 Echo 记录](experiments/evidence/wifi-rate-control/packets.csv)

## 离线复核

下载仓库后，在根目录使用 Python 3.11 或更高版本运行以下命令。仅需标准库，无需启动网页、抓包或安装 ns-3。

~~~sh
python -B -X utf8 tools/verify.py
~~~

[核验程序](tools/verify.py)按顺序检查报告目录和仓库链接、[逐帧字段](delivery/frames/check.py)、[应用与仿真数据](tools/verify_evidence.py)以及[19 项工作台回放](course/check.py)。文件摘要见[报告和插图清单](delivery/report.sha256)。任何一步失败都会返回非零退出码。

报告保留课堂操作结果、补测与仿真记录。工作台的 01–13 使用[单独构造的练习输入](course/public_cases.json)，14–18 读取公开测量记录或摘录，19 读取仿真回调。工作台样例中的帧号和地址只用于该次练习。仓库不分发课程教材、整包课堂抓包和个人信息。

## 打开浏览器工作台

Windows 安装 64 位 Python 3.13（含 `py` 启动器）和 Node.js 22.12 或更高兼容版本（含 npm），在仓库根目录双击 **启动课程工作台.cmd**。首次会安装依赖、构建前端并打开本机页面，需要联网。默认地址为 `http://127.0.0.1:8765`。可以从实验 07 的 IPv4 分片入手，选中一片，查看缺失时对应的字节区间。结束时在启动窗口按 Ctrl+C。[Windows 启动入口](启动课程工作台.cmd) · [Linux 与 WSL 操作步骤](docs/复现实验.md#workbench)

## 仓库目录

| 目录 | 内容 |
| --- | --- |
| [course/](course/README.md) | 题目、公开练习输入、逐题回放与断言 |
| [network/](network/README.md) | 帧与协议解析、Cisco 记录复核、Linux 隔离拓扑、逐次下载记录 |
| [experiments/](experiments/README.md) | Python Web、Java、邮件、Streamlit、ns-3 实现与各自的观测文件 |
| [frontend/](frontend/README.md) · [backend/](backend/README.md) | 学生工作台、教师评阅页面、运行 API、任务队列及证据存取 |
| [delivery/](delivery/README.md) · [tools/](tools/) | 逐帧摘录、报告图表数据、离线核验与制图脚本 |
| [docs/](docs/README.md) | 公开版报告、源码导读与本机实操指南 |
