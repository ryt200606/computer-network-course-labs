# 19 项课程实验评阅导航

题号沿用正式报告。Cisco 指导书取前四题，Wireshark 指导书十题均列出，其中原一、四、七、八为导论点名的题目。网络开发按报告中的顺序排列，最后一项为选做仿真。[课程定义与取证清单](labs.json) · [返回仓库首页](../README.md)

**从 GitHub 阅读**　每行先给教师原题的核对事项，再给可以直接检查的输入、算法或结果。01–13 的「样例」都是构造数据。14–18 的公开文件来自受控运行，有的保留逐次记录，有的只保留选定字段。19 的 CSV 使用 ns-3 仿真时钟。正式报告、原指导书、Sybex 回显、历史抓包及课程原版应用随教师本地提交包保存。表中「原包」指这份本地材料。[公开输入](public_cases.json) · [原包回放入口](archive_replay.py)

**在本地核一题**　在仓库根目录运行 `python -m course.replay 07 runtime/review-07`，可在输出目录的 `public-input.json` 和 `result.json` 对照输入、断言和数据来源。运行 `python -m course.check` 可在临时目录完成 19 项离线核对。持有课程原包时，将环境变量 `NETLAB_ARCHIVE` 指向冻结 ZIP，再执行同一命令即可切换输入。[逐题回放](replay.py) · [整套检查](check.py)

## 一、路由器与交换机（01–04）

| 题号与教师原题 | 公开样例怎么读 | 原包中可以追到什么 |
| --- | --- | --- |
| **01　Cisco IOS 入门**。模式切换、帮助与编辑、保存配置及口令。 | 顺着四个提示看，Console 验证发生在进入用户模式前，enable 验证发生在提升特权时。[提示顺序](public_cases.json#L49) | Sybex 模拟器有四次重登，对照 `RouterA>en` 前后的提示，可分别判断两种口令是否启用。[四组回显判读](../network/review.py#L24) |
| **02　配置 1900 交换机**。管理地址、接口、连通性及 MAC 地址表。 | 地址末字节为 `02` 的帧应发往 `port-2`。先按 MAC 查表，再看观测端口。[学习表输入](public_cases.json#L57) | 同一网关的两次探测分别为 0/5、5/5；末次 MAC 表的两个动态接口为 Ethernet 0/4、0/6。[探测与 MAC 表核对](../network/review.py#L43) |
| **03　配置 IP 路由**。比较静态、缺省、RIP、IGRP 四种配置与选路。 | 目的 `192.0.2.160` 同时匹配缺省、/24、/25，最长前缀 /25 选中 `right`。[三条候选路由](public_cases.json#L71) | 静态、缺省、IGRP 和 RIP 的 Sybex 回显按阶段保存。核对纯 RIP 时，分别取 A/B/C 末次协议列表、路由表与对应探测。[三台路由器的判读代码](../network/review.py#L57) |
| **04　管理 Cisco 互联网**。连通性、TFTP 备份与恢复、远程登录、名称解析、CDP。 | 比较传输前后两段内容的 SHA-256，并看 `post_restart_observed` 为什么为假。[传输样例](public_cases.json#L89) · [摘要计算](replay.py#L73) | 定位上传完成、下载 `[OK]`、最终确认后返回提示符三个事件。Flash 写后校验和冷启动映像仍缺证据。[三段回显的检查条件](../network/review.py#L101) |

## 二、Wireshark 协议分析（05–14）

| 题号与教师原题 | 可打开的输入与观察 | 对照原题时要看什么 |
| --- | --- | --- |
| **05　Wireshark 使用**。列协议，求 GET 到对应 OK 的时间，读出两端 IP。 | 在 DNS、TCP、HTTP 三帧中应用 HTTP 显示过滤器，命中第 3 帧。[三帧样例](public_cases.json#L94) | 正式抓包的 GET #4 到响应 #8 相隔 52.930 ms。核对时保留抓包名和帧号，历史 PCAP 在原包中。[HTTP 字节流解析](../network/review.py#L164) |
| **06　使用 Wireshark 分析以太网帧与 ARP 协议**。读源、目的 MAC，判断跨网段时帧应交给谁。 | 样例请求查询 `192.0.2.8`，同一地址的应答给出末字节为 `08` 的 MAC。[ARP 请求与应答](public_cases.json#L112) | 在原抓包中比较 ARP 广播、应答和发往远端 IP 的帧；目的 MAC 指向本地网关。另有隔离拓扑执行器，可比较同一 SYN 过路由器前后的 MAC 与 TTL。[原包字段核对](../network/review.py#L182) · [双点观察](../network/live.py#L512) |
| **07　使用 Wireshark 分析 IP 协议**。查 DHCP 网关、DNS，分析 5,000 B UDP 的分片和不分片上限。 | 样例三片偏移以 8 B 为单位。移去第二片，缺口为 `[1480, 2960)`；完整 IP 载荷为 3,200 B，其中 8 B 为 UDP 首部。[三片输入](public_cases.json#L125) · [交互分析](../frontend/src/PacketAnalysis.tsx) | 课程同名样本实际承载 ICMP；原包另有 5,000 B UDP 应用载荷的四片实抓。MTU 1,500 B、IPv4 首部 20 B 时，不分片的 UDP 应用载荷上限为 1,472 B。[原包重组算法](../network/packets.py#L146) |
| **08　利用 Wireshark 分析 ICMP 和 DHCP 协议**。比较 Ping、Traceroute 的 ICMP 类型及超时引文，分析地址分配。 | 对照序号 1–4 的 Echo 请求与应答，缺序号 2，回应率 3/4。再按顺序核对 DHCP 的 Discover、Offer、Request、ACK。[两组样例](public_cases.json#L150) | 原包有 TTL 受限时的 Type 11 回包；DHCP 首次获取、续租、释放、再获取应按事务和客户端分别匹配。[报文判读](../network/review.py#L209) · [隔离租约场景](../network/live.py#L693) |
| **09　使用 Wireshark 分析 TCP 协议**。从 SYN、SYN/ACK 读初始序号、标志、确认号。 | 样例双向初始序号为 100 和 700，握手 ACK 为 101 和 701。相对 ACK 129 确认正文区间 `[1, 129)`；第 4、5 帧覆盖同一段。[序号输入](public_cases.json#L169) · [字节区间计算](../frontend/src/packetRanges.ts) | 课程握手在原包 #236、#237。公开样例中的重复发送用来学习累计 ACK；原题另列的两道双端找丢段题标为「不做」。[原始 TCP 字段的读取](../network/teaching.py#L49) |
| **10　使用 Wireshark 分析 UDP**。读长度、解释不可达与 TCP 重传，比较同量业务开销。 | 样例应用载荷 32 B、UDP 长度 40 B，差额 8 B；同量 TCP 载荷和 20 B TCP 首部另列。[长度字段](public_cases.json#L2) · [计算口径](replay.py#L164) | 指导书的 5,000 B 示例和另抓的同量业务要分别计算。原包中教师示例的两个端点文件同散列，无法据它们重建不同端点的丢段过程。[独立实抓的检查条件](../network/review.py#L239) |
| **11　利用 Wireshark 分析协议 HTTP**。基本 GET、条件请求、长对象、嵌入对象、认证，共 18 问。 | 200 响应分两段交付 `network` 和 `s`，合计 8 B，与 Content-Length 相同。[正文样例](public_cases.json#L8) | 原包按流关联 200、302、304、401，并可回查请求行和重组后的响应。核对缓存命中时，留意条件请求与下一资源请求的区别。[HTTP 流与状态检查](../network/review.py#L164) |
| **12　利用 Wireshark 分析 DNS 协议**。操作 nslookup，核对查询与应答端口。原书末尾 1–12 问为 HTTP，第 13 问为 DNS。 | 三个教学查询分别有 1 个答案、NXDOMAIN、无响应。隔离 DNS 执行器另设域名存在但无相应类型记录的条件。[三个查询](public_cases.json#L18) · [四种条件的执行器](../network/live.py#L573) | 原包的 HTTP 题用课程 IETF 样本核查；DNS 应按事务配对，查询的目的端口和回答的源端口均为 53。[原包事务匹配](../network/review.py#L249) |
| **13　使用 Wireshark 分析 FTP 协议**。计时，区分控制与数据端口，核对 LIST、RETR 字节数。 | 样例控制回复为 150、226，数据分块为 32、64、32 B，共 128 B。[控制回复与分块](public_cases.json#L37) | 原包有课程 lab9 和独立隔离 FTP 的两条数据连接，可按被动端口定位并核验 RETR 的 131,072 B。校园 FTP 现场重做仍缺接入条件。[原包数据连接核对](../network/review.py#L265) |
| **14　使用 Wireshark 分析 SMTP 和 POP3 协议**。跟踪投递、取回，判断 Date 能否证明投递时间。 | 隔离服务实测的公开摘要内，STAT 报告 3 封、843 B，恰好等于三封 281 B；三个 UID 唯一且稳定。[公开计数字段](../experiments/evidence/mail/public-summary.json) · [投递与取回实现](../experiments/mail_lab.py) | 原包有隔离账号的 SMTP、POP3 对话，发送端 Date 与接收端时间具有不同来源。原指导书所问历史账号缺原始登录记录。 |

## 三、网络开发（15–18）

| 题号与教师任务 | 公开实现与结果 | 可直接复核的观察 |
| --- | --- | --- |
| **15　Python Web 服务器**。同一程序在 Windows、Linux 启动并用浏览器访问，附加题运行静态站点。 | [socket 服务端](../experiments/web_server.py) · [协议检查](../experiments/web_checks.py) · [Windows 排队读数](../experiments/evidence/web/queue.json) · [Linux 排队读数](../experiments/evidence/web-linux/queue.json) | 两客户端受控实测中，第二个请求的耗时在单工作线程和四工作线程下分别为 Windows 563.35 / 12.84 ms、Linux 554.97 / 2.94 ms。两边浏览器原截图随正式报告保存。 |
| **16　Java UDP 组播**。指导书要求同组两至三台电脑互收，检查网卡入组及异组行为。 | [Java 组播实现](../experiments/java/MulticastLab.java) · [序号字段](../experiments/evidence/multicast/public-sequence.json) · [双 QEMU 客体验证器](../experiments/qemu/verify_guests.py) | 公开序列同组收到 9 条、8 个不同序号，序号 1 两次到达，异组为空。双虚拟机的身份和链路记录另在本地提交包；实体电脑跨机组播仍待现场验证。 |
| **17　Java HTTP 吞吐量与延迟测量**。运行原例、截图并修改比较，测量真实 HTTP。 | [Java 计时代码](../experiments/java/HttpMeasure.java) · [超时与恢复三次请求](../experiments/evidence/http-delay/mixed.jsonl) · [40 次限速实测](../network/evidence/shaping/measurements.jsonl) · [配对复算脚本](../tools/summarize_rates.py) | 每次有效吞吐量为 `read_body_bytes × 8 / (total_ms × 1000)` Mbit/s。课程服务端的 10、20 Mbit/s 两档各十次，中位数为 9.5133、18.9163 Mbit/s。报告另列早期各五次所得 9.563065、19.119988 Mbit/s，其原始日志在本地提交包。 |
| **18　Streamlit 应用**。分别运行平方与 Iris，观察参数变化后的计算和预测。 | [公开 Iris 页面](../experiments/iris_course.py) · [AppTest 检查](../experiments/iris_probe.py) · [双浏览器实测字段](../experiments/evidence/iris/browser/public-checks.json) · [两会话与课程页面说明](../experiments/README.md) | 观察三个状态：A 起始 K=3、setosa；B 改 K=5 和花瓣尺寸后为 virginica；A 再把 K 改为 1，B 的控件和分类保持。公开页独立编写，历史浏览器字段来自课程页面。平方 8→64 及两个课程原程序见本地提交包。 |

## 四、ns-3 网络仿真（19，选做）

**19　三节点 Wi-Fi 仿真**　指导书要求验证安装、运行三节点 802.11n Ad Hoc 的五次 UDP Echo，用 tcpdump 或 Wireshark 读取物理层抓包，并查看节点与事件。本题另有两节点广播示例，和三节点请求／回应使用不同的场景源码。[两节点广播示例](../experiments/wireless/course-simple-adhoc.cc) · [三节点 Echo 场景](../experiments/wireless/wifi.cc) · [运行脚本](../experiments/wireless/run.sh)

在各条件的 CSV 中按同一业务序号配对 TX 和 RX，用仿真时刻之差除以 1,000 得到毫秒。第一轮序号 0 冷启动为 `(2006756 − 2000000) / 1000 = 6.756 ms`，仅 ARP 预热为 2.920 ms，UDP 流量预热为 0.480 ms。后四包另取中位数。三条件各有两轮，值均来自 ns-3；三节点的原始无线抓包与 NetAnim 回放在本地提交包。[冷启动](../experiments/evidence/wifi/cold/callbacks.csv) · [仅 ARP 预热](../experiments/evidence/wifi/arp-only/callbacks.csv) · [UDP 预热](../experiments/evidence/wifi/traffic-warm/callbacks.csv) · [全部六组回调](../experiments/evidence/wifi/) · [绘图数据](../delivery/图表/figure-data.json)
