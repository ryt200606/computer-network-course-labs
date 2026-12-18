# 实验报告与源码对照

[44 页 PDF](../docs/report.pdf) · [在线正文](../docs/report.md) · [实验定义](labs.json) · [逐帧摘录](../delivery/frames/README.md) · [核对方法](../docs/复现实验.md#offline)

点击题号可打开报告中的对应小节，页码与提交版一致。01–04 为路由与交换，05–14 为 Wireshark，其中 05、08、11、12 对应指导书指定的第一、四、七、八项。15–18 为网络开发，19 为选做仿真。

[工作台 01–13 的练习样例](public_cases.json)用于演练判读方法，表格把它们与报告中的实际记录分列。例如，实验 07 实际发送的数据报分成四片，工作台练习使用三片。14–18 的回放根据公开的实测记录或摘录生成，19 使用 ns-3 仿真时钟。

从仓库根目录执行 `python -B -X utf8 tools/verify.py` 可分别检查报告、记录和练习。第 44 页的[跨网段下载](../docs/report.md#discussion)来自一次独立采集，[两侧抓包和 Java 日志](../delivery/README.md#download)可相互核对。

## 一、路由器与交换机（01–04）

| 题号与教师原题 | 公开样例怎么读 | 报告中的观测与判读 |
| --- | --- | --- |
| **[01　Cisco IOS 入门](../docs/report.md#lab-01)**<br>第 5 页。模式切换、帮助与编辑、保存配置及口令。 | 顺着四个提示看，Console 验证发生在进入用户模式前，enable 验证发生在提升特权时。[提示顺序](public_cases.json#L49) | 在报告的四次 Console 重登对照中，比较进入用户模式和提升特权时的提示，区分线路口令与特权口令。[四组回显判读](../network/review.py#L24) |
| **[02　配置 Catalyst 1900 交换机](../docs/report.md#lab-02)**<br>第 7 页。管理地址、接口、连通性及 MAC 地址表。 | 地址末字节为 `02` 的帧应发往 `port-2`。先按 MAC 查表，再看观测端口。[学习表输入](public_cases.json#L57) | 图 2-2 中已有两个动态 MAC 表项，首次探测网关仍为 0/5。配置并启用 RouterA 接口后，复测为 5/5。[探测与 MAC 表核对](../network/review.py#L43) |
| **[03　配置 IP 路由](../docs/report.md#lab-03)**<br>第 9 页。比较静态、缺省、RIP、IGRP 四种配置与选路。 | 目的 `192.0.2.160` 同时匹配缺省、/24、/25，最长前缀 /25 选中 `right`。[三条候选路由](public_cases.json#L71) | 四种配置各有 8 组探测，每组均为 5/5。要区分所用路由，还需读路由来源、下一跳和协议列表。[三台路由器的判读代码](../network/review.py#L57) |
| **[04　管理 Cisco 互联网路由器](../docs/report.md#lab-04)**<br>第 12 页。连通性、TFTP 备份与恢复、远程登录、名称解析、CDP。 | 比较传输前后两段内容的 SHA-256，并看 `post_restart_observed` 为什么为假。[传输样例](public_cases.json#L89) · [摘要计算](replay.py#L73) | 定位上传完成、下载 `[OK]`、最终确认后返回提示符三个事件。Flash 写后校验和冷启动映像仍缺证据。[三段回显的检查条件](../network/review.py#L101) |

## 二、Wireshark 协议分析（05–14）

| 题号与教师原题 | 可打开的输入与观察 | 对照原题时要看什么 |
| --- | --- | --- |
| **[05　Wireshark 使用](../docs/report.md#lab-05)**<br>第 15 页 · [帧表](../delivery/frames/05.csv)。列协议，求 GET 到对应 OK 的时间，读出两端 IP。 | 在 DNS、TCP、HTTP 三帧中应用 HTTP 显示过滤器，命中第 3 帧。[三帧样例](public_cases.json#L94) | 报告中 #4 发出 GET，#6 已有 200 OK 和完整首部，#8 收齐正文。两个计时终点分别对应 4.176 ms 和 52.930 ms。[时间差复算](../tools/make_report_evidence.py) |
| **[06　Ethernet II 与 ARP](../docs/report.md#lab-06)**<br>第 16 页。读源、目的 MAC，判断跨网段时帧应交给谁。 | 样例请求查询 `192.0.2.8`，同一地址的应答给出末字节为 `08` 的 MAC。[ARP 请求与应答](public_cases.json#L112) | 图 6-1 的目的 MAC 指向网关，目的 IP 指向远端服务器。另一次双端补测在 TCP 8081 上观察到同一 SYN 转发时 MAC 改变、TTL 减一。[双点观察](../network/live.py#L512) |
| **[07　IPv4 协议与分片](../docs/report.md#lab-07)**<br>第 17 页 · [帧表](../delivery/frames/07.csv)。查 DHCP 网关、DNS，分析 5,000 B UDP 的分片和不分片上限。 | 样例三片偏移以 8 B 为单位。移去第二片，缺口为 `[1480, 2960)`；完整 IP 载荷为 3,200 B，其中 8 B 为 UDP 首部。[三片输入](public_cases.json#L125) · [交互分析](../frontend/src/PacketAnalysis.tsx) | 课程样本承载的是 ICMP。图 7-1 中重新发送的 5,000 B UDP 应用数据分为四片，IP 载荷共 5,008 B。MTU 1,500 B、IPv4 首部 20 B 时，单个 UDP 数据报不分片可携带 1,472 B 应用数据。[重组算法](../network/packets.py#L146) |
| **[08　ICMP 和 DHCP](../docs/report.md#lab-08)**<br>第 18 页 · [帧表](../delivery/frames/08.csv)。比较 Ping、Traceroute 的 ICMP 类型及超时引文，分析地址分配。 | 对照序号 1–4 的 Echo 请求与应答，缺序号 2，回应率 3/4。再按顺序核对 DHCP 的 Discover、Offer、Request、ACK。[两组样例](public_cases.json#L150) | 图 8-1 的超时应答引用原始 Echo，图 8-2 的 11 帧覆盖首次分配、主动续租、释放、重新申请。两次获配相同地址，须按事务号和消息类型区分。[报文判读](../network/review.py#L209) · [隔离租约场景](../network/live.py#L693) |
| **[09　TCP](../docs/report.md#lab-09)**<br>第 20 页 · [帧表](../delivery/frames/09.csv)。从 SYN、SYN/ACK 读初始序号、标志、确认号。 | 样例双向初始序号为 100 和 700，握手 ACK 为 101 和 701。相对 ACK 129 确认正文区间 `[1, 129)`；第 4、5 帧覆盖同一段。[序号输入](public_cases.json#L169) · [字节区间计算](../frontend/src/packetRanges.ts) | 图 9-1 对应课程帧 #236–238。两个方向的 SYN 各消耗一个序号。原题另列的两道双端找丢段题标为「不做」。[TCP 字段读取](../network/teaching.py#L49) |
| **[10　UDP 与 TCP 对比](../docs/report.md#lab-10)**<br>第 22 页 · [帧表](../delivery/frames/10.csv)。读长度、解释不可达与 TCP 重传，比较同量业务开销。 | 样例应用载荷 32 B、UDP 长度 40 B，差额 8 B；同量 TCP 载荷和 20 B TCP 首部另列。[长度字段](public_cases.json#L2) · [计算口径](replay.py#L164) | 课程 tcp.pcapng 与 udp.pcapng 内容相同。另测 5,000 B 应用数据，双向 IPv4 总长之和为 TCP 5,848 B、UDP 5,140 B。TCP 多出的 708 B 包括数据段首部差额 120 B、握手 172 B、纯确认 260 B 和关闭连接 156 B。[检查条件](../network/review.py#L239) |
| **[11　HTTP](../docs/report.md#lab-11)**<br>第 23 页 · [帧表](../delivery/frames/11.csv)。基本 GET、条件请求、长对象、嵌入对象、认证，共 18 问。 | 200 响应分两段交付 `network` 和 `s`，合计 8 B，与 Content-Length 相同。[正文样例](public_cases.json#L8) | 报告用 #977/#988 与 #3303/#3310 对照同一资源的 200 和 304。在另一份隔离抓包中，后发的 b.svg 先完成。按两个客户端端口分别配对请求与响应。[HTTP 流与状态检查](../network/review.py#L164) |
| **[12　DNS](../docs/report.md#lab-12)**<br>第 25 页。操作 nslookup，核对查询与应答端口。原书末尾 1–12 问为 HTTP，第 13 问为 DNS。 | 三个教学查询分别有 1 个答案、NXDOMAIN、无响应。隔离 DNS 执行器另设域名存在但无相应类型记录的条件。[三个查询](public_cases.json#L18) · [四种条件的执行器](../network/live.py#L573) | 报告用课程 IETF 样本回答 HTTP 问题。指定域名补抓中，MIT 的 NS 查询与应答为 #5/#6，清华网站的 A 查询与应答为 #9/#10。两组均向 UDP 53 查询并从 53 收到应答。[事务匹配](../network/review.py#L249) |
| **[13　FTP](../docs/report.md#lab-13)**<br>第 27 页。计时，区分控制与数据端口，核对 LIST、RETR 字节数。 | 样例控制回复为 150、226，数据分块为 32、64、32 B，共 128 B。[控制回复与分块](public_cases.json#L37) | 报告用课程 lab9.pcapng 回答三题。隔离环境另测 RETR，按 PASV 端口找到数据连接，核对 131,072 B 正文。校园 FTP 端点尚未实测。[数据连接核对](../network/review.py#L265) |
| **[14　SMTP 与 POP3](../docs/report.md#lab-14)**<br>第 29 页。跟踪投递、取回，判断 Date 能否证明投递时间。 | 隔离服务实测的公开摘要内，STAT 报告 3 封、843 B，恰好等于三封 281 B；三个 UID 唯一且稳定。[公开计数字段](../experiments/evidence/mail/public-summary.json) · [投递与取回实现](../experiments/mail_lab.py) | 图 14-1、14-2 对应单封邮件，另一次多封实验检查逆序取件和 UID 稳定性。发件人填写的 Date 不能单独证明投递时间。课程材料缺少历史账号的登录报文。 |

## 三、网络开发（15–18）

| 题号与教师任务 | 公开实现与结果 | 可直接复核的观察 |
| --- | --- | --- |
| **[15　Python Web 服务器](../docs/report.md#lab-15)**<br>第 31 页。同一程序在 Windows、Linux 启动并用浏览器访问，附加题运行静态站点。 | [socket 服务端](../experiments/web_server.py) · [协议检查](../experiments/web_checks.py) · [Windows 排队读数](../experiments/evidence/web/queue.json) · [Linux 排队读数](../experiments/evidence/web-linux/queue.json) | 两客户端受控实测中，第二个请求的耗时在单工作线程和四工作线程下分别为 Windows 563.35 / 12.84 ms、Linux 554.97 / 2.94 ms。两边浏览器的响应见[图 15-1](../docs/report.md#fig-15-1)和[图 15-2](../docs/report.md#fig-15-2)。 |
| **[16　Java UDP 组播](../docs/report.md#lab-16)**<br>第 33 页。指导书要求同组两至三台电脑互收，检查网卡入组及异组行为。 | [Java 组播实现](../experiments/java/MulticastLab.java) · [序号字段](../experiments/evidence/multicast/public-sequence.json) · [双 QEMU 客体验证器](../experiments/qemu/verify_guests.py) | 单机测试 TTL 为 0，同组收到 9 条、8 个不同序号，异组收到 0 条。报告的双虚拟机实验使用 TTL 1，两台客机共用一台宿主机。物理双机仍待现场验证。 |
| **[17　Java HTTP 吞吐量与延迟测量](../docs/report.md#lab-17)**<br>第 34 页。运行原例、截图并修改比较，测量真实 HTTP。 | [Java 计时代码](../experiments/java/HttpMeasure.java) · [超时与恢复三次请求](../experiments/evidence/http-delay/mixed.jsonl) · [40 次限速实测](../network/evidence/shaping/measurements.jsonl) · [配对复算脚本](../tools/summarize_rates.py) | 用 `read_body_bytes × 8 / (total_ms × 1000)` 求 Mbit/s。课程服务在 10、20 Mbit/s 两档各测十次，中位数分别为 9.5133、18.9163 Mbit/s。同轮先取高低档之比，再取十对的中位数，得到 1.9877。 |
| **[18　Streamlit 应用](../docs/report.md#lab-18)**<br>第 38 页。分别运行平方与 Iris，观察参数变化后的计算和预测。 | [公开 Iris 页面](../experiments/iris_course.py) · [AppTest 检查](../experiments/iris_probe.py) · [双浏览器实测字段](../experiments/evidence/iris/browser/public-checks.json) · [两会话与课程页面说明](../experiments/README.md) | 图 18-1 展示 8 的平方为 64。双浏览器中 A 起始 K=3，预测 setosa。B 调整 K 和花瓣尺寸后预测 virginica。A 再把 K 改为 1，B 保持原值。公开页面独立编写，实测读数来自课程页面。 |

## 四、ns-3 网络仿真（19，选做）

**[19　三节点 Wi-Fi 仿真](../docs/report.md#lab-19)**　第 40 页　指导书要求验证安装、运行三节点 802.11n Ad Hoc 的五次 UDP Echo，用 tcpdump 或 Wireshark 读取物理层抓包，并查看节点与事件。本题另有两节点广播示例，和三节点请求／回应使用不同的场景源码。[两节点广播示例](../experiments/wireless/course-simple-adhoc.cc) · [三节点 Echo 场景](../experiments/wireless/wifi.cc) · [运行脚本](../experiments/wireless/run.sh)

在各条件的 CSV 中按同一业务序号配对 TX 和 RX，用仿真时刻之差除以 1,000 得到毫秒。第一轮序号 0 冷启动为 `(2006756 − 2000000) / 1000 = 6.756 ms`，仅 ARP 预热为 2.920 ms，UDP 流量预热为 0.480 ms。后四包另取中位数。三种条件各有两轮。节点拓扑和 NetAnim 回放见报告。[冷启动](../experiments/evidence/wifi/cold/callbacks.csv) · [仅 ARP 预热](../experiments/evidence/wifi/arp-only/callbacks.csv) · [UDP 预热](../experiments/evidence/wifi/traffic-warm/callbacks.csv) · [全部六组回调](../experiments/evidence/wifi/) · [绘图数据](../delivery/图表/figure-data.json)

**为什么预填 ARP 后首包仍然慢？** 在同一运行编号下，用仅预填 ARP 的首包 RTT 减去提前交换 UDP 的首包 RTT。每种速率策略配对 10 次，差值中位数在默认策略下为 2,440 μs，固定 HtMcs0 后为 +8 μs，固定 HtMcs7 后为 −8 μs。该拓扑下的差距主要与速率选择有关。固定数据速率也更换了速率管理器，其他 MAC 机制未单独控制。[补测条件与复算方法](../experiments/wireless/rate_control/README.md) · [逐包记录](../experiments/evidence/wifi-rate-control/packets.csv)
