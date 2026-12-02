# 计算机网络课程实验 · 源码与复现指南

本仓库对应《计算机网络课程实验报告》的 19 项实验，涵盖 Cisco 路由与交换 4 项、Wireshark 协议分析 10 项、网络开发 4 项和 ns-3 无线仿真 1 项。教师可先复算一张图，再循着“题目定义 → 执行器 → 原始记录 → 判定”阅读源码。课程目录使用与纸质报告相同的两位编号。

## 从一张图开始

实验 17 比较同一份 8 MiB 文件在两档限速下的下载。以下命令只读仓库里的 40 条逐次记录，使用 Python 标准库，不启动网络实验。

```sh
git clone https://github.com/ryt200606/computer-network-course-labs.git
cd computer-network-course-labs
python tools/summarize_rates.py
```

| 服务端 | 10 Mbit/s 下的中位有效吞吐 | 20 Mbit/s 下的中位有效吞吐 | 每对先算高档/低档，再取中位数 |
| --- | ---: | ---: | ---: |
| 课程 Python Web 服务 | 9.5133 Mbit/s | 18.9163 Mbit/s | 1.9877 |
| Python 标准库 HTTP 服务 | 9.5106 Mbit/s | 18.9390 Mbit/s | 1.9902 |

每个服务端各有 10 对测量，相邻轮次交替高低档的顺序。每行的有效吞吐量等于实读正文的位数除以整次请求耗时。脚本重新计算每一行，检查重复轮次、正文长度、内容摘要及失败数，再统计中位数。原报告里 **9.563065 / 19.119988 Mbit/s** 来自更早批次，每档各五次。两批结果可分别复核。[40 条原始数值](network/evidence/shaping/measurements.jsonl) · [标准库复算脚本](tools/summarize_rates.py)

![实验17逐轮限速与配对吞吐比](delivery/图表/17-限速配对.png)

还可直接检查两份独立证据：

- 打开三行 Java 测量记录。第一行成功，第二行首部超时，第三行恢复。同一尝试只出现一次，失败记录的吞吐量为空。调整首部等待后，`headers_ms` 和 `first_body_ms` 给出首部与正文首字节各自的时刻。[三次请求](experiments/evidence/http-delay/mixed.jsonl) · [首部延迟对照](experiments/evidence/http-delay/result.json)
- 打开无线回调 CSV。前三列依次是事件、业务序号和仿真时刻（微秒）。同序号的 RX 时刻减去 TX 时刻就是这包的 RTT。冷启动样本的序号 0 在 2,000,000 µs 发出，2,006,756 µs 收回，RTT 为 6.756 ms。接着与只预填 ARP 的同序号对照。[冷启动回调](experiments/evidence/wifi/cold/callbacks.csv) · [ARP 预热回调](experiments/evidence/wifi/arp-only/callbacks.csv)

![实验19冷启动和两种预热下的模拟RTT](delivery/图表/19-无线RTT.png)

重建以上两张报告插图只需已保存的数据、Python、Matplotlib 和本机中文字体（例如微软雅黑或 Noto Sans CJK SC）。运行以下命令会输出两张 300 dpi PNG 和含逐样本数值、数据摘要及计算口径的 JSON。[制图源码](tools/build_figures.py) · [图表数据](delivery/图表/figure-data.json)

```sh
python -m pip install matplotlib
python tools/build_figures.py --output runtime/figures
```

## 逐题核对公开练习

克隆后运行 `python -m course.check`。它在临时目录按 01–19 顺序计算每项的教学断言，并打印题号、数据来源和判定。01–13 使用仓库内的公开构造样例，14–19 使用随仓库提供的实测或仿真字段。若教师已取得完整课程提交包，可将 `NETLAB_ARCHIVE` 指向其中的课程冻结 ZIP，再按原证据复核。

## 在浏览器中使用工作台

开发配置使用 Python 3.13、Node.js 22.12 或更高的兼容版本。Windows 在克隆后的仓库根目录执行以下命令。首次安装依赖需要联网。课程提交的完整离线 ZIP 已包含编译好的前端和 Windows 3.13 x64 的 Python 核心依赖。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py313.lock.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m backend.cli serve --host 127.0.0.1 --port 8765
```

实验 07 的分片练习允许忽略一个分片并定位字节缺口，实验 09 的时间线可以从 ACK 回溯已确认的正文区间。公开构造样例与教师原始包会显示各自的数据来源。

打开 `http://127.0.0.1:8765`。个人模式自动进入本地教师工作区。选题后先写预测，再选择场景。每次结果都带运行编号；点开指标、原始文件和报文字段可继续核对。使用“运行与对照”并排查看两次同题同场景的参数与结果。停止时在服务窗口按 Ctrl+C。

Linux/macOS 可用 `python3 -m venv .venv` 和 `.venv/bin/python -m pip install -r backend/requirements.txt python-docx` 安装核心及 Word 导出依赖，使用 `npm` 构建前端。在 Linux 或 WSL 安装对应工具后可运行网络命名空间场景。班级模式使用 PostgreSQL，同机教师和不同学生分别登录，教师发布作业、查看证据并评分。本课程的班级验收使用同一宿主上的独立浏览器会话。[班级部署与接口](backend/README.md)

## 19 项实验从哪里读

| 报告编号 | 实验 | 阅读源码时重点核对 |
| --- | --- | --- |
| 01 | Cisco IOS | 对照四份重登条件，区分 Console 认证与提升特权。 |
| 02 | Catalyst 1900 | 将最后一次网关探测与接口和 MAC 学习状态对应。 |
| 03 | IP 路由 | 看代码如何选择每台路由器末次完整输出，再匹配前缀和下一跳。 |
| 04 | 设备管理 | 分别记录 TFTP 传输、擦写确认和写后校验的证据。 |
| 05 | Wireshark | 按抓包名、帧号与字段定位，遇到两个抓包中相同帧号时分别引用。 |
| 06 | Ethernet II / ARP | 在路由器两侧检查目的 IP、下一跳 MAC 及 TTL。 |
| 07 | IPv4 分片 | 按标识、偏移和 MF 位重组，检查缺失区间及重组内容。 |
| 08 | ICMP / DHCP | 配对探针与应答，按事务号和客户端标识区分租约周期。 |
| 09 | TCP | 追踪序号、累计 ACK 与双向序列空间。 |
| 10 | UDP / TCP | 对比相同业务载荷的应用交付、帧长及协议开销。 |
| 11 | HTTP | 关联条件 GET、304、重定向与承载响应的 TCP 流。 |
| 12 | DNS | 区分有答案、无该类型记录、NXDOMAIN 与超时。 |
| 13 | FTP | 从被动端口定位数据连接，复核 131072 B 文件。 |
| 14 | SMTP / POP3 | 用 Message-ID、正文与 UIDL 区分同邮箱的多封邮件。 |
| 15 | Python Web | 比较分段请求、单线程排队、有界并发和超时恢复。 |
| 16 | Java 组播 | 用运行号和序号检查入组交付、重复和乱序；报告注明节点部署方式。 |
| 17 | Java HTTP 测量 | 对照声明长度与实读字节，查看截断、首部等待和故障后恢复。 |
| 18 | Streamlit | 检查平方与 Iris 基线、网络数据交互、两浏览器的输入与预测隔离。 |
| 19 | ns-3 Wi-Fi | 分别阅读两节点广播和三节点 Echo，按业务序号配对首包与稳态 RTT。 |

**阅读入口**

| 想回答的问题 | 源文件 |
| --- | --- |
| 各题要求什么、如何判定？ | [19 项课程定义](course/labs.json) · [Cisco 和协议复核](network/review.py) · [报文解析与重组](network/packets.py) |
| 跨网段拓扑和两端抓包如何建立？ | [隔离网络执行器](network/live.py) |
| 首部、首字节、正文和整次耗时在哪里测？ | [Java HTTP 客户端](experiments/java/HttpMeasure.java) · [Python Web 服务端](experiments/web_server.py) |
| 组播和邮件如何校对内容？ | [Java 组播](experiments/java/MulticastLab.java) · [邮件实验](experiments/mail_lab.py) |
| 仿真怎样处理丢包、乱序？ | [三节点 Echo](experiments/wireless/wifi.cc) · [无线数据处理](experiments/wireless/fields.py) |
| 网页与评分如何追到同一运行？ | [React 工作台](frontend/src/Workbench.tsx) · [FastAPI 运行接口](backend/main.py) · [执行队列](backend/worker.py) · [作业与评阅](backend/teaching.py) |

## 从源码执行一次新实验

在新的输出目录运行。例如 Windows 下已配置 Python 3.13 和 JDK 17 的终端可以执行：

```powershell
.\.venv\Scripts\python.exe -m experiments.live http runtime/http-first
.\.venv\Scripts\python.exe -m experiments.live web runtime/web-first
```

Java 场景会新建回环服务并测量完整响应、无声明长度、正文截断、首部超时和恢复。打开 `runtime/http-first/result.json` 检查教学断言，再打开 `mixed.jsonl` 逐行核对测量终态。Python Web 场景比较单槽与有界并发的两客户端耗时。使用新的输出目录可以保留上一轮的证据。Web 工作台还能配置首部等待、文件大小、两个限速档位与配对数。

需要独立 Linux 网络命名空间、抓包、QEMU 或 ns-3 的实验应按模块说明准备相应环境。审阅成果优先使用随附数据；只有实现、参数或环境发生变化且旧记录不能回答新问题时，才需要重做对应长测。[应用与无线场景](experiments/README.md) · [隔离网络实采](network/README.md)

## 公开源码与正式提交的材料范围

公开仓库提供实现、公开练习和经筛选的实测数据。公开练习在界面中标注来源。课程提交的完整离线包另含历史冻结输入、原始抓包与终端回显、逐题回放、正式 Word/PDF 和部署手册。教师评阅历史试题时可用随交付的离线工作台核对对应原件。实际 Flash 写后校验、校园 FTP、历史账号原件和物理双机组播仍标为待现场核验。无线 RTT 来自 ns-3 仿真；双 QEMU 组播来自同一宿主的两个虚机。
