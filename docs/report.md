# 计算机网络课程实验报告

[阅读 44 页 PDF](report.pdf)　·　[逐题查源码](../course/README.md)　·　[查看实测记录](../delivery/README.md)　·　[复核数据](复现实验.md#offline)

本报告包括 4 项路由与交换实验、10 项 Wireshark 协议分析、4 项网络开发实验和 1 项 ns-3 选做实验。各部分保留指导书中的实验名称，全文用 01–19 连续编号。图号沿用提交版。课堂样例、隔离网络和仿真分别计时，帧号只在各自抓包中有效。

<a name="index"></a>

## 实验目录

| 题号 | 实验 | 起始页 | 记录或判读方法 |
|---:|---|---:|---|
| 01 | [Cisco IOS 入门](#lab-01) | 5 | [登录模式判读](../network/review.py#L24) |
| 02 | [配置 Catalyst 1900 交换机](#lab-02) | 7 | [MAC 与可达性判读](../network/review.py#L43) |
| 03 | [配置 IP 路由](#lab-03) | 9 | [路由表判读](../network/review.py#L57) |
| 04 | [管理 Cisco 互联网路由器](#lab-04) | 12 | [存储与恢复判读](../network/review.py#L101) |
| 05 | [Wireshark 使用](#lab-05) | 15 | [逐帧字段](../delivery/frames/05.csv) |
| 06 | [Ethernet II 与 ARP](#lab-06) | 16 | [另一次双端抓包](../network/evidence/netpath/) |
| 07 | [IPv4 协议与分片](#lab-07) | 17 | [逐帧字段](../delivery/frames/07.csv) |
| 08 | [ICMP 和 DHCP](#lab-08) | 18 | [逐帧字段](../delivery/frames/08.csv) |
| 09 | [TCP](#lab-09) | 20 | [逐帧字段](../delivery/frames/09.csv) |
| 10 | [UDP 与 TCP 对比](#lab-10) | 22 | [逐帧字段](../delivery/frames/10.csv) |
| 11 | [HTTP](#lab-11) | 23 | [逐帧字段](../delivery/frames/11.csv) |
| 12 | [DNS](#lab-12) | 25 | [DNS 事务判读](../network/review.py#L249) |
| 13 | [FTP](#lab-13) | 27 | [FTP 会话判读](../network/review.py#L265) |
| 14 | [SMTP 与 POP3](#lab-14) | 29 | [多封邮件复测](../experiments/evidence/mail/public-summary.json) |
| 15 | [Python Web 服务器](#lab-15) | 31 | [Windows 排队记录](../experiments/evidence/web/queue.json) |
| 16 | [Java UDP 组播](#lab-16) | 33 | [独立序号对照](../experiments/evidence/multicast/public-sequence.json) |
| 17 | [Java HTTP 吞吐量与延迟测量](#lab-17) | 34 | [40 次下载](../network/evidence/shaping/measurements.jsonl) |
| 18 | [Streamlit 应用](#lab-18) | 38 | [双浏览器记录](../experiments/evidence/iris/browser/public-checks.json) |
| 19 | [三节点 Wi-Fi 仿真](#lab-19) | 40 | [固定速率对照](../experiments/wireless/rate_control/README.md) |
|  | [综合讨论与结论](#discussion) | 44 | [双端抓包与复算](../delivery/README.md) |

## 实验概况

本报告收录路由与交换 4 项、Wireshark 协议分析 10 项、网络开发 4 项和 ns-3 无线仿真 1 项。抓包指导书指定的实验 1、4、7、8 对应目录 05、08、11、12。

### 实验记录（北京时间）

- **11 月 13 日**　05–08、10–18 留有抓包或程序日志。07 捕获首片的时间为 15:55:19，14 的收件服务器于 15:59:30 记录邮件。
- **11 月 23 日**　08 补抓 ICMP 和 DHCP，18 固定输入比较不同 K 值，19 记录 ns-3.48 仿真环境。
- **12 月 2 日**　完成跨路由双端抓包、DNS 对照、16 双虚拟机组播、17 双服务限速和 18 双浏览器会话验证。
- **12 月 12 日**　在 ns-3.41 中补做 60 次仿真，按序号核对两端抓包和应用回调。
- **课堂记录**　01–04 和 09 的课堂日期仅记至 11 月。04 的独立路由跟踪和 09 的 TCP 对照抓包录于 11 月 13 日。

### 主要实验结果

| 实验部分 | 验证方法与主要发现 |
|---|---|
| 路由器与交换机 | 相同拓扑下，四种路由配置各收到 40/40 个应答。RouterA 到同一目的网段的下一跳未变，路由表中的来源标记随配置改变。 |
| Wireshark 协议分析 | 同一 SYN 经路由器转发后，两端 MAC 均改变，IP 地址不变，TTL 从 64 降至 63。传输 5,000 B 正文时，TCP 比 UDP 多用 708 B 的 IPv4 流量。 |
| 网络开发 | 交替设置 10 和 20 Mbit/s 限速，逐轮下载同一份 8 MiB 文件。每种服务各测 10 对，课程服务和参考服务的吞吐量之比（高档／低档）中位数分别为 1.9877 和 1.9902。 |
| ns-3 无线仿真 | 仅预填 ARP 比先交换 UDP 慢 2.440 ms，往返传输多用 2.424 ms。固定速率后，两档差值为 +8 μs 和 −8 μs。 |

## 第一部分 路由器与交换机

<a name="lab-01"></a>

### 01　实验一 Cisco IOS 入门

第 5 页　·　[登录模式判读](../network/review.py#L24)　·　[返回目录](#index)

#### 一、实验目的

掌握 Cisco IOS 模式切换、上下文帮助和命令编辑，验证运行配置与启动配置的关系。通过 Console、VTY 和特权认证识别不同的访问控制位置，配置路由器名称、横幅和接口。

#### 二、实验仪器与环境

Windows 11 宿主机、VMware Workstation 17.5、课程 Windows XP Professional 离线镜像副本、Sybex CCNA Virtual Lab e-trainer。RouterA、RouterB 和 RouterC 为模拟设备。

#### 三、实验过程与结果

**1.**　从 Router&gt; 执行 enable 进入 Router#，再用 configure terminal 进入配置模式。配置 hostname RouterA、Ethernet0 地址 172.16.10.1/24，通过 no shutdown 启用。启动配置回显显示保存前后的差异，RouterA#copy run start 回显 Building configuration... 和 [OK]。

**2.**　将当前终端历史容量设为 5，执行 show history 检查，并切换 terminal no editing 与 terminal editing。为验证行首编辑，先录入 how clock，按 Ctrl+A 再输入 s，运行后得到 show clock 的回显。按上箭头并回车，成功重复命令。两组 Tab 补全见思考题第 9 题。

<a name="fig-1-1"></a>

![图 1-1  Sybex 中的命令历史与 Tab 补全回显](figures/fig-1-1.png)

图 1-1  Sybex 中的命令历史与 Tab 补全回显

**3.**　配置 Console、AUX、VTY 线路口令及 enable secret，设置 MOTD 与 login 横幅。在同一模拟器中逐项切换 Console 登录认证与特权口令，对照结果见第 15 题。AUX 仅核对配置，VTY 的拒绝与成功登录见实验四。

**4.**　在模拟器副本中执行 erase start，返回 [OK]。随后 show start 报告启动 NVRAM 未初始化或校验和异常。执行 reload 后提示符恢复为 Router&gt;，再次查看启动配置仍为空。此处的提示出现在主动擦除之后，实验中无需将其判定为物理存储故障。

#### 四、实验思考题

**1.**　IOS 的常用模式有用户 EXEC Router&gt;、特权 EXEC Router#、全局配置 Router(config)#、接口配置 Router(config-if)#、线路配置 Router(config-line)# 和路由配置 Router(config-router)#。在用户 EXEC 输入 enable，进入特权 EXEC 后输入 configure terminal 即可进入全局配置。

**2.**　enable 进入特权 EXEC，disable 退回用户 EXEC，exit 退出当前子模式或结束当前 EXEC 会话。配置模式下可用 end 或 Ctrl+Z 直接返回特权 EXEC。

**3.**　在 Router# 输入 configure，当提示配置来源时输入 terminal 或接受默认的终端来源。可合为 configure terminal，其常见缩写为 conf t。

**4.**　cl? 查找以 cl 开头的关键字。clock ? 显示 clock 的下一级选项。继续输入 clock set ?、clock set 11:34:23 ?、clock set 11:34:23 22 November ? 可逐步得到时分秒、日期及年份的输入提示。出现 &lt;cr&gt; 表示参数齐全，可以按回车提交。show clock 用于核验设置结果。

**5.**　Ctrl+P 或上箭头取上一条命令。Ctrl+N 或下箭头取较新的一条命令。

**6.**　Ctrl+A 移至行首，Ctrl+E 移至行末，Ctrl+F 向前一字符，Ctrl+B 向后一字符，Ctrl+P 调出上一条历史命令。

**7.**　? 提供上下文帮助。单独输入可列出当前模式支持的命令，紧跟字符可匹配关键字前缀，在完整命令或参数后加空格输入可查看下一参数。使用帮助本身不提交该命令。

**8.**　用 show history 查看终端会话中缓存的命令。默认记录 10 条，用 terminal history size 5 或 terminal history size 20 调整当前会话的上限。本次在容量为 5 时查看了缓存输出。

**9.**　Tab 可补齐当前模式下唯一匹配的命令关键字。terminal his&lt;Tab&gt; 所需关键字是 terminal history，本次 Sybex 进一步补出 terminal history size。termin&lt;Tab&gt; 实测补成 terminal。前缀不唯一时可继续输入字符，或用 ? 检查匹配项。

**10.**　terminal editing 打开高级命令编辑，terminal no editing 关闭。可在输入未提交的命令行上，比较切换前后 Ctrl+A、Ctrl+E 与历史调用的效果。

**11.**　show running-config 显示 RAM 中当前配置。show startup-config 显示启动时载入的配置。copy run start 将运行配置写入启动存储。erase start 清除启动配置。reload 重启设备。擦除后重启时如出现保存提示，应拒绝再次写入运行配置。

**12.**　Console 从本地重新打开会话验证 line console 0 的 password 和 login，Telnet 从另一台设备连接以验证 line vty 0 4 上的认证。进入用户 EXEC 后执行 enable，验证由 enable secret 设置的第二级口令。三者分别控制本地接入、远程接入和提升权限。

**13.**　在全局配置模式下输入 hostname RouterA，提示符随即改为 RouterA(config)#。

**14.**　用 banner motd #消息# 和 banner login #消息# 配置横幅，首尾分隔符相同。对照结束后实际执行 no banner motd、no banner login，再次登录，两条横幅均消失，线路口令仍生效。

**15.**　若 Console 没有用户模式口令，Sybex 既可能只显示 MOTD，也可能同时显示 MOTD 与 login 横幅。下表每次均退出后重新进入 Console，两条横幅保持配置，仅切换线路认证与 enable secret。这个模拟器的 login 横幅随特权口令设置变化，线路口令决定进入用户 EXEC 时是否需要认证。表中分别列出刚进入用户模式时的提示和执行 enable 后的提示。

| Console 登录 | 特权口令 | 重登时显示的横幅 | 执行 enable |
|---|---|---|---|
| 免线路口令 | 无 | MOTD | 直接进入 RouterA# |
| 免线路口令 | 有 | MOTD、login | 提示输入特权口令 |
| 验证线路口令 | 无 | 线路口令后显示 MOTD | 直接进入 RouterA# |
| 验证线路口令 | 有 | 线路口令后显示两条横幅 | 提示输入特权口令 |

**16.**　RouterA 的 int e0、int s0、int to0 分别选择以太网、串口和令牌环接口。为三个接口分别配置 172.16.10.1、172.16.20.1、172.16.15.1，掩码均为 255.255.255.0，并执行 no shutdown。Serial0 使用 description WAN link to RouterB 标明链路，TokenRing0 使用 ring-speed 16 设定 16 Mbit/s。RouterB 的两个串口以 bandwidth 56 声明路由度量参考带宽，并以 clock rate 56000 提供 56,000 bit/s 的串行时钟。

**17.**　在本拓扑中 RouterB 的 Serial0、Serial1 为物理 DCE，RouterA、RouterC 的对应端口为 DTE。DCE 提供时钟，DTE 随线路时钟同步，故只在 B 的两个 DCE 接口上设置 clock rate。

#### 五、实验中遇到的问题及其解决过程

Sybex 拒绝 show ip interface brief 后，我分别查接口状态、运行配置和直连路由，核对接口是否启用、地址是否正确。clock set 改变了日期，时间仍按原时钟推进。我重新登录并记录两类横幅和口令提示的先后顺序，结果见第 15 题。

<a name="lab-02"></a>

### 02　实验二 配置 Catalyst 1900 交换机

第 7 页　·　[MAC 与可达性判读](../network/review.py#L43)　·　[返回目录](#index)

#### 一、实验目的

从 Catalyst 1900 的菜单与 CLI 进入管理界面，配置交换机管理地址和默认网关。观察动态 MAC 地址学习，验证恢复出厂设置对已配置参数的影响。

#### 二、实验仪器与环境

课程 XP 离线虚拟机、Sybex CCNA Virtual Lab e-trainer、模拟 Catalyst 1900（WS-C1912-A）、RouterA 和以太网测试拓扑。

#### 三、实验过程与结果

**1.**　从交换机入口菜单选择 M 查看管理功能，再选择 K 进入 CLI。show running-config 列出 Ethernet 0/1 至 0/12，show version 汇总显示 15 Fixed Ethernet/IEEE 802.3 interface(s)。该 show version 输出未列出 IOS 版本号。

**2.**　设定 hostname 1900A，配置 ip address 172.16.10.3 255.255.255.0 和 ip default-gateway 172.16.10.1。同一拓扑中 RouterA Ethernet0 启用并配置 172.16.10.1/24 后，交换机 ping 从 0/5 变为 5/5。

**3.**　show mac-address-table 显示 2 个动态条目，0000.0C8E.DDC3 在 Ethernet 0/4，00E0.9872.23F1 在 Ethernet 0/6。分别执行 show start、copy start，CLI 均返回 % Invalid input detected at '^' marker.。MAC 表回答帧从哪个端口进入。管理 IP 的可达性另由上一步对 172.16.10.1 的应答判断。

**4.**　在副本中执行 delete nvram，确认恢复出厂设置并重新进入 CLI。执行 show ip 后，IP Address、Subnet Mask、Default Gateway 三个字段为空，Management VLAN:  1。

<a name="fig-2-1"></a>

![图 2-1  Sybex 恢复出厂设置后的管理地址回显](figures/fig-2-1.png)

图 2-1  Sybex 恢复出厂设置后的管理地址回显

#### 四、实验思考题

**1.**　show run 中有 Ethernet 0/1 至 Ethernet 0/12，共 12 个可见的编号配置段。

**2.**　本次 show version 输出显示 Catalyst 1900（486sxl）、硬件版 5 和 15 个固定 Ethernet/IEEE 802.3 接口，未列出 IOS 版本号。运行配置列出的接口段数和版本输出的设备汇总应分别记录，不能从两者推断具体硬件的端口组成。

**3.**　本实验的二层交换机设置一个管理 IP。配好 172.16.10.3/24，且 RouterA 172.16.10.1/24 接口处于可用状态时可直接 ping，两者同一子网，查询目的 MAC 后即可发送，跨子网管理时才使用默认网关。同网段探测收到 5/5 个应答。

**4.**　show mac-address-table 查看 MAC 地址和交换端口的映射。交换机从入帧源地址学习端口，查目的地址来决定是否定向转发。未知单播在相应 VLAN 内向其他可转发端口泛洪。

**5.**　指导书描述 1900 的运行配置自动保存到 NVRAM，CLI 可用 show running-config 查看生效值。可用 delete nvram 删除初始配置，独立查看或手动保存启动配置的路由器操作在本次模拟交换机上不可用。恢复后 show ip 字段清空是实际观测。

**6.**　show start 和 copy start 都返回 % Invalid input detected at '^' marker.。

**7.**　入口菜单 M 为管理菜单、K 为命令行、I 为 IP 配置。主菜单提供控制台设置（C）、系统（S）、网络管理（N）、端口配置（P）、端口寻址（A）、端口统计详情（D）、监控（M）、虚拟局域网（V）、组播注册（R）、固件（F）、RS-232 接口（I）、使用情况摘要（U）、帮助（H）、命令行（K）、退出管理控制台（X）。

#### 五、实验中遇到的问题及其解决过程

交换机已学到两个动态 MAC 地址，连续五次探测网关却都失败。我检查同网段的 RouterA，给 Ethernet0 补上地址并启用接口。再次探测得到 5/5 个应答。MAC 表可以证明交换机收到过帧，网关接口仍需单独核对。

<a name="fig-2-2"></a>

![图 2-2　初测时两个动态 MAC 表项仍在，五次探测均未收到应答](figures/fig-2-2.png)

图 2-2　初测时两个动态 MAC 表项仍在，五次探测均未收到应答

修复后  在原交换机上重新探测，终端日志 02E_连通性复测.txt 记录如下。

~~~text
1900A#ping 172.16.10.1
Success rate is 100 percent (5/5), round-trip min/avg/max = 4/4/4 ms
~~~

<a name="lab-03"></a>

### 03　实验三 配置 IP 路由

第 9 页　·　[路由表判读](../network/review.py#L57)　·　[返回目录](#index)

#### 一、实验目的

在同一个三路由器拓扑上分别配置静态路由、缺省与静态组合路由、RIP 和 IGRP。比较路由来源、下一跳和动态度量，用双向探测核验路由可用性。

#### 二、实验仪器与环境

课程 XP 离线虚拟机、Sybex CCNA Virtual Lab e-trainer。拓扑包括 RouterA、RouterB、RouterC、交换机和模拟主机。

#### 三、实验过程与结果

各接口使用 /24 掩码，通过 ip address 配置并用 no shutdown 启用。A、C 的 TokenRing0 设为 16 Mbit/s。B 的两条串口为 DCE，clock rate 56000 设置时钟，bandwidth 56 以 kbit/s 声明协议度量使用的带宽。

| 路由器 | Ethernet0 | Serial0 | Serial1 | TokenRing0 |
|---|---|---|---|---|
| A | 172.16.10.1 | 172.16.20.1 | — | 172.16.15.1 |
| B | 172.16.30.1 | 172.16.20.2 | 172.16.40.1 | — |
| C | 172.16.50.1 | 172.16.40.2 | — | 172.16.55.1 |

<a name="fig-3-1"></a>

![图 3-1  三路由器的实验拓扑和链路地址](figures/fig-3-1.png)

图 3-1  三路由器的实验拓扑和链路地址

四阶段在相同地址下逐次配置，完成后分别保存。A 经 172.16.20.2，C 经 172.16.40.1 访问其非直连网段，B 分别经 A 的 172.16.20.1 和 C 的 172.16.40.2 到两侧 LAN。

| 阶段 | 实际配置与路由证据 | 每组应答数 |
|---|---|---|
| 静态 | 三台使用 ip route。A 到 172.16.50.0/24 为 S [1/0]，下一跳 172.16.20.2 | 8 组均 5/5 |
| 缺省与静态 | 保留 B 的静态路由，A、C 删除四条明细并各加 0.0.0.0/0 与 ip classless。A、C 均出现 S&#42; | 8 组均 5/5 |
| RIP | A、C 去除缺省路由，B 去除静态路由。三台执行 router rip 和 network 172.16.0.0。A 到 172.16.50.0/24 显示 R [120/2] | 8 组均 5/5 |
| IGRP | 三台执行 no router rip，再配置 router igrp 10 和 network 172.16.0.0。A 到 172.16.50.0/24 显示 I [120/2] | 8 组均 5/5 |

四阶段均用同一组目标。A 探测 172.16.50.1 和 172.16.55.1，C 探测 172.16.10.1 和 172.16.15.1，B 分别探测这四个地址。每个组合发 5 次 Echo，8 组共 40 次，各阶段全部收到应答。以 A 访问 172.16.50.1 为例，四次都转给 B 的 172.16.20.2。区别在于 A 匹配的是静态明细、缺省项、RIP 还是 IGRP 路由。判断纯 RIP 阶段时，再核对三台设备最后一次协议输出及各目的网段的路由来源。

<a name="fig-3-2"></a>

![图 3-2  RouterA 的 IGRP 路由及两组远端 Echo 回显](figures/fig-3-2.png)

图 3-2  RouterA 的 IGRP 路由及两组远端 Echo 回显

#### 四、实验思考题

**1.**　建立到 172.16.10.0/24、下一跳为 172.16.20.1 的静态路由：ip route 172.16.10.0 255.255.255.0 172.16.20.1。

**2.**　在全局配置模式输入 router rip，在路由进程模式输入 network 10.0.0.0。题目使用 10.0.0.0，实验拓扑则使用 network 172.16.0.0。

**3.**　在支持 IGRP 的版本上输入 router igrp 10，再输入 network 172.16.0.0。此配置的自治系统号为 10，参与同一 IGRP 域的邻居应采用一致的 AS 号。

**4.**　指向 172.16.50.3 的缺省路由命令为 ip route 0.0.0.0 0.0.0.0 172.16.50.3。下一跳必须可达。

**5.**　使用 copy startup-config running-config，把启动配置复制到 DRAM 并与当前运行配置合并。若要求完全替换运行配置，应另行使用符合目标 IOS 版本的恢复方法。

**6.**　使用 copy running-config startup-config 保存，常用缩写为 copy run start。

**7.**　show ip protocols 查看运行中的 IP 路由协议、通告网络和计时器。Sybex 对复数命令返回无效输入，在此使用 show ip protocol。路由表使用 show ip route 查看。

**8.**　指导书图 1 的四路由器拓扑有直连 A → B 的 19.2 kbit/s 链路，另有 A → C → D → B 的三段 T1 链路。RIP 以跳数为度量，1 跳优于 3 跳，选择直连。在 IOS 中以 router rip、network 10.0.0.0 启用题设通告。IGRP 在默认权重下以瓶颈带宽的倒数项和路径累计时延相加。取每段串行链路时延 20 ms 作为估算条件，按整数截断计算，直连度量约 ⌊10^7 ÷ 19.2⌋ + 2000 = 522833，T1 路径约 ⌊10^7 ÷ 1544⌋ + 3 × 2000 = 12476，共同的 LAN 项不影响该比较。估算条件下 IGRP 选择三段 T1，以 router igrp 10、network 172.16.0.0 配置。两者均属于距离向量协议。RIP 的有效跳数上限为 15，度量 16 表示不可达。IGRP 能反映带宽和时延差异。该计算用于原题拓扑，实验实测使用另一组三路由器拓扑。

#### 五、实验中遇到的问题及其解决过程

缺省阶段的回显同时出现 S&#42; 与 Gateway of last resort is not set，因此将配置、下一跳及远端应答一起核对。要将 RIP 与 IGRP 分开观察，在课程副本上用 Sybex 接受的 no router igrp 清除 IGRP，在 A、C 执行 no ip classless。三台最后一次 show ip protocol 均只列出 RIP，更新周期 30 s、默认距离 120。最终路由表只有 C、R 条目，A 和 C 经 B 到对端 LAN 的路由为 [120/2]，B 到两侧 LAN 为 [120/1]。八组探测均为 5/5。

<a name="fig-3-3"></a>

![图 3-3　清除 IGRP 后，RouterA 的 RIP 路由及两组 5/5 应答](figures/fig-3-3.png)

图 3-3　清除 IGRP 后，RouterA 的 RIP 路由及两组 5/5 应答

Sybex 的 IGRP 路由表仍以 [120/2] 显示该条目，单数 show ip protocol 列出 IGRP AS 10、默认距离 100 与 K1=1、K3=1。由于同一模拟器的两类回显不一致，用 I 路由标记、协议输出和连通性验证配置，按本节第 8 题的带宽和时延条件另行推算度量。

<a name="lab-04"></a>

### 04　实验四 管理 Cisco 互联网路由器

第 12 页　·　[存储与恢复判读](../network/review.py#L101)　·　[返回目录](#index)

#### 一、实验目的

用 ping、路由跟踪和 Telnet 分别检查可达性、经过的节点和远程认证。通过 TFTP 备份模拟 IOS 映像并执行恢复交互，对照操作前后的版本与 Flash 目录，另用主机名表和 CDP 核验名称解析与直连邻居。

#### 二、实验仪器与环境

课程 XP 离线虚拟机、Sybex CCNA Virtual Lab e-trainer、实验三 A–B–C 拓扑及模拟 TFTP 主机 172.16.30.2。独立的路由跟踪拓扑使用 WSL2 Ubuntu、Linux 网络命名空间、traceroute、tcpdump 和 TShark。

#### 三、实验过程与结果

| 操作 | 实测结果 |
|---|---|
| 主机与 TFTP 可达性 | HostA 172.16.10.2 到 RouterC Token Ring 172.16.55.1 收到 4/4。RouterA 到 TFTP 主机 172.16.30.2 收到 5/5。 |
| 备份 | copy flash tftp，按提示选择 c2500-d-l_113-5.bin 和 TFTP 主机。校验显示 OK，上传结束显示 Upload to server done，模拟用时 40 s。 |
| 恢复 | 从 172.16.30.2 下载 c2500-d-l_113-5.bin，回显 Loading … [OK]。接受最终擦写确认后返回 RouterA#，再次 ping 同一主机，收到 5/5。写后目录与版本的核对见本节问题分析。 |
| VTY 与主机名表 | A 连接 C 的 172.16.40.2，起初 TCP 连接打开后显示 Password required, but none set。配置 C 的 VTY 口令后重新连接，输入口令进入 RouterC#。A 用 ip host 建立 routerb → 172.16.20.2 和 routerc → 172.16.40.2，按名称 ping 各得 5/5。 |
| VTY 免口令对照 | 在离线模拟 RouterB 的 line vty 0 4 下设置 no login。RouterA 按 routerb 解析 172.16.20.2，ping 得 5/5。RouterA#telnet routerb 回显 Trying 172.16.20.2 ... Open，随后直接显示 RouterB#。 |
| CDP | A 发现 RouterB，双方端口均为 Serial0。show cdp entry &#42; 显示邻居 172.16.20.2。设置 cdp timer 90 后发送周期从 60 s 改为 90 s，保持时间仍是 180 s。 |

<a name="fig-4-1"></a>

![图 4-1  TFTP 备份上传完成及模拟耗时](figures/fig-4-1.png)

图 4-1  TFTP 备份上传完成及模拟耗时

<a name="fig-4-2"></a>

![图 4-2  映像下载回显 【OK】，最终擦写确认后返回 RouterA#](figures/fig-4-2.png)

图 4-2  映像下载回显 [OK]，最终擦写确认后返回 RouterA#

Sybex 路由器不接受 traceroute 172.16.50.1，模拟 HostA 的 tracert 未返回跳点。独立的 WSL2 隔离拓扑对 192.0.2.10 的 ICMP 路由跟踪返回 192.0.2.2 → 192.0.2.6 → 192.0.2.10。前两跳返回 ICMP Type 11、Code 0，目的端返回 Echo Reply。上述三个地址均来自 Linux 拓扑。

#### 四、实验思考题

**1.**　将 IOS 映像从路由器 Flash 复制到 TFTP 主机，使用 copy flash tftp。先确认 ping 172.16.30.2 成功，查清实际源文件，再按提示填写 TFTP 地址与目标名，最后观察传输成功或错误信息。

**2.**　用 copy tftp flash 从 TFTP 服务器载入映像。本次在最终擦写提示处确认后直接返回 RouterA#，同一会话可继续查询和 ping。实物恢复还应核对平台兼容性、容量与映像校验值，并在重启后用 show version 确认启动映像。图中能分别读到备份完成、下载 [OK] 和接受最终确认的回显。Flash 写后校验和冷启动均无验证记录。

**3.**　ping 使用 ICMP Echo 测试 IP 可达性。tracert 或 traceroute 逐步提高探测 TTL，由中间设备的 ICMP 超时消息识别经过的跳点。telnet 测试目标 TCP 端口和远程终端服务的认证。三项分别观察连通性、沿途节点及服务行为，结果可能不同。

#### 五、实验中遇到的问题及其解决过程

恢复前后，show version 均显示运行映像 c2500-d-l_113-5.bin。show flash 两次均列出 c2500-ds-l_113-9.bin，长度 7,890,728 B，标记为 Read ONLY。前者查询运行版本，后者查看存储目录。日志能确认下载与同一会话中的连通性，尚缺写后校验和冷启动记录，无法判定新映像已生效。

RouterC 首次 Telnet 的 TCP 连接已建立，故拒绝原因是 VTY 认证设置。连接 RouterB 时，RouterA 缺少实验三的接口和路由配置，ping routerb 为 0/5，telnet routerb 超时。恢复 A 的接口和路由协议后，用同一主机名探测得到 5/5，并成功免口令登录。RouterB 的超时发生在建立 TCP 连接之前，RouterC 的拒绝发生在身份验证阶段。

<a name="fig-4-3"></a>

![图 4-3　RouterA 探测 RouterC 收到 5/5 个应答，通过 VTY 认证后进入 RouterC#](figures/fig-4-3.png)

图 4-3　RouterA 探测 RouterC 收到 5/5 个应答，通过 VTY 认证后进入 RouterC#

## 第二部分 Wireshark 协议分析

<a name="lab-05"></a>

### 05　实验一 Wireshark 使用

第 15 页　·　[逐帧字段](../delivery/frames/05.csv)　·　[返回目录](#index)

#### 一、实验目的

在 Wireshark 中选择捕获接口，保存抓包并展开 Ethernet II、IPv4、TCP 和 HTTP 字段。由 Windows 的 curl.exe 访问 WSL 上的静态页面。在 WSL 的 eth0 用 tcp port 18080 捕获流量，再用 Decode As 将该端口解码为 HTTP，应用显示过滤器 http。

#### 二、实验仪器与环境

Windows 11 curl.exe、WSL2 Ubuntu 24.04 eth0、Python HTTP/1.1 服务器、Wireshark 和 TShark 4.2.2。

#### 三、实验过程与结果

先请求 /index.html，再携带上次响应给出的修改日期请求同一路径。首次返回 200 OK 和 89 B 正文，第二次返回 304 Not Modified。20 帧中有 4 帧通过 http 过滤器。按 TCP 端口区分两次连接。展开 #8 的重组信息，可追溯到 #6 的首部。下表以抓包首帧为时间原点，另列出过滤后未单独显示的 #6。

| 报文或事件 | 帧号 | 相对时间（s） | 地址方向 |
|---|---|---|---|
| GET /index.html HTTP/1.1 | 4 | 0.001166835 | 172.25.144.1:53951 → 172.25.144.87:18080 |
| 200 OK 状态行与首部 | 6 | 0.005343300 | 172.25.144.87:18080 → 172.25.144.1:53951 |
| 89 B 正文到齐，完成重组 | 8 | 0.054097181 | 172.25.144.87:18080 → 172.25.144.1:53951 |
| GET（If-Modified-Since） | 15 | 0.120299894 | 172.25.144.1:53952 → 172.25.144.87:18080 |
| HTTP/1.1 304 Not Modified | 17 | 0.122349657 | 172.25.144.87:18080 → 172.25.144.1:53952 |

<a name="fig-5-1"></a>

![图 5-1  自抓 HTTP 请求和重组后的 200 响应](figures/fig-5-1.png)

图 5-1  自抓 HTTP 请求和重组后的 200 响应

#### 四、实验思考题

**1.**　未应用显示过滤器时，Protocol 列显示 TCP 与 HTTP。展开明细可见 Ethernet II 和 IPv4 层。

**2.**　以 #4 为起点，#6 收到首部，用时 4.176 ms。#8 收齐正文，用时 52.930 ms。按原始时刻相减，首部到达后还等了 48.754 ms。

**3.**　捕获点所见客户端 IPv4 为 172.25.144.1，服务器 IPv4 为 172.25.144.87。

#### 五、实验中遇到的问题及其解决过程

Windows 未安装抓包驱动，我改在 WSL 的 eth0 上捕获请求，并将 18080 端口解码为 HTTP。起初我把 #8 当作响应开始。回查 TCP 流才看到 #6 的状态行，因而分别按首部到达和正文收齐计时。

<a name="lab-06"></a>

### 06　实验二 Ethernet II 与 ARP

第 16 页　·　[另一次双端抓包](../network/evidence/netpath/)　·　[返回目录](#index)

#### 一、实验目的

观察 Ethernet II 封装和 ARP 的首次地址解析，验证跨网段发送时以太网目的地址与 IP 目的地址的作用范围。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、三个隔离 Linux 网络命名空间、veth、iproute2、Python 3 HTTP 服务、curl、Wireshark 和 TShark 4.2.2。

#### 三、实验过程与结果

客户端 192.0.2.2/30 经过路由器 192.0.2.1/30、198.51.100.1/30 访问服务端 198.51.100.2/30。客户端网卡 MAC 是 02:00:00:00:01:02，路由器两侧分别是 02:00:00:00:01:01 和 02:00:00:00:02:01，服务端 MAC 是 02:00:00:00:02:02。新命名空间内的客户端邻居表起初为空，在客户端链路执行 curl http://198.51.100.2:18082/ 后建立 192.0.2.1 → 02:00:00:00:01:01 邻居项。

课程 arp.pcapng 的 #20 是广播请求，#927/#928 是另一组单播邻居探测。按指导书暂时停用 IPv4 解码即可只读链路层。在现用 Wireshark 中，也可折叠 IPv4，直接展开 Ethernet II 和 ARP 字段。下表采用隔离客户端首次解析时的连续 #1/#2，核对请求目标与应答发送者。

| 自抓帧 | 内容 | Ethernet 目的 MAC | 主要字段 |
|---|---|---|---|
| #1 | ARP Request | ff:ff:ff:ff:ff:ff | EtherType 0x0806、Opcode 1、目标 IP 192.0.2.1 |
| #2 | ARP Reply | 02:00:00:00:01:02 | EtherType 0x0806、Opcode 2、网关发送 MAC 02:00:00:00:01:01 |
| #6 | HTTP GET / | 02:00:00:00:01:01 | EtherType 0x0800、目的 IPv4 198.51.100.2 |
| #10 | 重组后的 HTTP 200 OK | 02:00:00:00:01:02 | 源 IPv4 198.51.100.2、Content-Length 65 B |

<a name="fig-6-1"></a>

![图 6-1  帧 6 的以太网目的地址为下一跳 MAC，IP 目的地址为远端主机](figures/fig-6-1.png)

图 6-1  帧 6 的以太网目的地址为下一跳 MAC，IP 目的地址为远端主机

另一次补测改用端口 8081，网卡地址与上表不同。两侧第 5 帧的初始序号均为 407005766，源、目的 IP 不变。路由器转发后，TTL 从 64 降至 63，目的 MAC 从 e2:52:67:50:fe:e4 改为 02:cd:53:fd:b2:e4。

#### 四、实验思考题

**1.**　从 #6 的 Ethernet II 源地址读得本实验客户端的 48 位 MAC 为 02:00:00:00:01:02。

**2.**　#6 的 Ethernet II 目的 MAC 为 02:00:00:00:01:01，对应客户端默认网关。IPv4 目的为异网 Web 服务器 198.51.100.2。路由器转发时重新封装下一段链路的以太网帧，跨网段通信仍以该服务器 IP 为目的。

#### 五、实验中遇到的问题及其解决过程

公网网页内容及浏览器缓存会影响是否发出新的请求。隔离的两段以太网保留了“客户端经网关访问异网 Web 服务”这一条件，也可在空邻居表下稳定观察广播。显示过滤器 arp 可单独分析邻居解析，再用 arp or http 将 ARP 与 HTTP 对照。

<a name="lab-07"></a>

### 07　实验三 IPv4 协议与分片

第 17 页　·　[逐帧字段](../delivery/frames/07.csv)　·　[返回目录](#index)

#### 一、实验目的

读取 DHCP 获得的 IPv4 配置，使用固定链路 MTU 验证 IPv4 分片、片偏移和接收端重组。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、MTU 1500 B 的隔离 veth 路由拓扑、Python 3 UDP 程序、Wireshark、TShark 和课程 DHCP、IPv4 分片样例。

#### 三、实验过程与结果

读取课程 dhcp.pcapng 第 1211 帧的 ACK，并与本次隔离 DHCP 结果对照。在实验二的隔离拓扑中关闭相关 veth 的 TX 校验和与分段、聚合卸载，明确允许 IPv4 分片。发送端将两份 5000 B 数据分别发送至 UDP 5103，接收端验证两个数据报的长度与 SHA-256。发送与接收四条校验记录均为 7d52d6495402c5dea9dfdac696deefcfa04f8d29e5371c6413c74fd9f63bf985。

| 自抓帧 | 标识 | MF | 偏移字段值 | 偏移字节 | IPv4 总长 | IPv4 数据长 |
|---|---|---|---|---|---|---|
| #1 / #5 | 0x71c9 / 0x71ca | 1 | 0 | 0 | 1500 B | 1480 B |
| #2 / #6 | 同组 ID | 1 | 185 | 1480 | 1500 B | 1480 B |
| #3 / #7 | 同组 ID | 1 | 370 | 2960 | 1500 B | 1480 B |
| #4 / #8 | 同组 ID | 0 | 555 | 4440 | 588 B | 568 B |

各片的 IPv4 首部均为 20 B，DF=0。将片偏移字段乘以 8，依次得到 0、1480、2960、4440 B。前三片各载 1480 B，末片载 568 B，共 5008 B。扣除首片中的 8 B UDP 首部，恰好恢复 5000 B 应用数据。实际收发的两组数据均完整。另在离线副本中移去第 2 帧，第一组便缺少区间 [1480, 2960) 的 1480 B。即使收到 MF=0 的末片，也只能确定终点，仍无法重组整个数据报。

<a name="fig-7-1"></a>

![图 7-1  Wireshark 信息列中的分片偏移（字节）与重组帧](figures/fig-7-1.png)

图 7-1  Wireshark 信息列中的分片偏移（字节）与重组帧

#### 四、实验思考题

**1.**　课程 dhcp.pcapng 第 1211 帧的 Router 选项是 202.204.54.1，本次隔离 DHCP 的 Router 选项为 192.0.2.1。

**2.**　同一课程 ACK 的 Domain Name Server 选项是 202.204.48.6、202.204.60.10，本次隔离实验的 DNS 选项为 192.0.2.1。两组值来自不同网络。

**3.**　在 MTU 1500、IPv4 首部 20 B 的实验链路上，一个 5000 B UDP 应用数据报分 4 片。无分片的 IPv4 数据报总长上限为 1500 B、IPv4 载荷为 1480 B、UDP 应用载荷为 1472 B。抓到的 Ethernet II 帧在此虚拟接口最大显示 1514 B（含 14 B Ethernet II 首部）。

#### 五、实验中遇到的问题及其解决过程

现有 ip-fragment_5000_isolated.pcapng 中 #158–161 的协议号为 1，实际为 ICMP 分片，末片总长 560 B。我另发 5000 B UDP 数据，仅在首片读取目的端口 5103。后续片不再携带 UDP 首部，须按源、目的 IP、协议号 17 和标识字段归组。与[图 7-1](#fig-7-1) 对照时，注意片偏移字段以 8 B 为单位。

<a name="lab-08"></a>

### 08　实验四 ICMP 和 DHCP

第 18 页　·　[逐帧字段](../delivery/frames/08.csv)　·　[返回目录](#index)

#### 一、实验目的

比较普通 Echo 探测和逐跳探测，利用超时报文内引用的首部找回原始请求。记录 DHCP 首次分配、续租、释放和重新申请，比较各阶段的事务 ID、地址和报文方向。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、Linux 网络命名空间、veth、ping、traceroute、dnsmasq、dhcpcd、Wireshark 和 TShark。公网样本取自 WSL eth0；重复测量及 DHCP 全过程均在隔离链路完成。

#### 三、实验过程与结果

在三节点隔离链路上，192.0.2.2 经路由器访问 198.51.100.2。客户端抓包的 #1–20 对应 10 对 Echo 请求与应答，丢包率为 0%，终端平均 RTT 为 0.081 ms。随后单独做逐跳探测。客户端收到的 #22 引用了 #21 的 IP 首部，说明 TTL 为 1 时由中间路由器返回超时。#23 将 TTL 提到 2，#24 收到目的端应答。

在隔离的客户端与 dnsmasq 之间捕获 UDP 67/68。本次完整抓包覆盖 11 个 DHCP 报文，起始租约为 120 s。以下 ICMP 与 DHCP 帧号各自从其抓包起点编号。

| 帧号 | 阶段与方向 | 可核对字段 |
|---|---|---|
| 1–4 | Discover → Offer → Request → ACK | 事务 ID 0x1e881c90，获配 192.0.2.100。 |
| 5、6 | 客户端单播续租，服务器 ACK | 事务 ID 0xdfda3f46，沿用原地址。 |
| 7 | 客户端发送 Release | 事务 ID 0x150bce4c，释放该租约。 |
| 8–11 | 重新 Discover、Offer、Request、ACK | 新事务 ID 0x291bc719，再次获配 192.0.2.100。 |

首次 ACK 后约 5.49 s，实验脚本主动执行 dhcpcd --renew，产生 #5–6 的单播续租。两次分配的地址均为 192.0.2.100/24，服务器、网关和 DNS 均为 192.0.2.1。Release 后地址和默认路由消失。客户端用新事务号发起 Discover，两者随新 ACK 恢复。这一顺序可区分续租和重新分配。

<a name="fig-8-1"></a>

![图 8-1  帧 22 的 TTL 超时与其中引用的原始 Echo 请求](figures/fig-8-1.png)

图 8-1  帧 22 的 TTL 超时与其中引用的原始 Echo 请求

<a name="fig-8-2"></a>

![图 8-2  同一条隔离链路上的 DHCP 分配、续租、释放与重新申请](figures/fig-8-2.png)

图 8-2  同一条隔离链路上的 DHCP 分配、续租、释放与重新申请

#### 四、实验思考题

##### Ping

**1.**　隔离抓包帧 1 的源地址为 192.0.2.2，目的地址为 198.51.100.2。

**2.**　帧 1 的 ICMP Type 为 8，Code 为 0，表示 Echo Request。

**3.**　帧 2 的 Type 为 0，Code 为 0，源、目的地址互换，标识符和序号与帧 1 对应。

##### Traceroute

**1.**　两帧都是 ICMP Echo Request（Type 8，Code 0）。普通 ping 的 #1 使用 TTL 64、标识符 4826。逐跳探针 #21 使用 TTL 1、标识符 5144，在第一跳触发超时。

**2.**　#22 由 192.0.2.1 返回，外层 ICMP 为 Type 11、Code 0。展开引用部分，内层 IPv4 源为 192.0.2.2，目的为 198.51.100.2，TTL 为 1。其 Echo 首部的标识符 5144、序号 1 及随后的 32 B 数据均与 #21 一致。

##### DHCP

**1.**　DHCP 使用 UDP。客户端端口 68，服务器端口 67。

**2.**　隔离实验的客户端获得 192.0.2.100，见 #4 的 Your IP Address 字段与客户端租约日志。

**3.**　服务器地址为 192.0.2.1，见 #4 的 Server Identifier 选项。

课程 dhcp.pcapng 的 #1196/#1209/#1210/#1211 同样构成一轮 DORA。其 ACK 为 202.204.54.134，服务器为 202.204.54.1。课程 dhcp-无线网.pcapng 的 #3/#4 为 Request/ACK，确认地址 192.168.1.8、服务器 192.168.1.1。

#### 五、实验中遇到的问题及其解决过程

将 DHCP 客户端放在专用 veth 链路中采集，释放租约时仅影响该客户端。在同一抓包中按事务 ID 配对请求和应答，再核对客户端地址及路由的删除与重建。隔离链路的 RTT 反映本机虚拟转发时延。另一次 WSL 公网对照访问 1.1.1.1，3 发 3 收，平均 RTT 为 10.779 ms。

<a name="lab-09"></a>

### 09　实验五 TCP

第 20 页　·　[逐帧字段](../delivery/frames/09.csv)　·　[返回目录](#index)

#### 一、实验目的

读取 TCP 握手和终止的标志位、原始序号及相对序号，观察 SACK 选项和一次快速重传。

#### 二、实验仪器与环境

Wireshark 和 TShark 4.2.2、课程 tcp.pcapng、<br>隔离网络 实验6-TCP与UDP对照自抓.pcapng。

#### 三、实验过程与结果

用帧号定位课程 TCP 三次握手，用 tcp.stream 确认同一连接，再展开 Sequence Number、Acknowledgment Number 和 Flags。SYN 占用一个序号，表中的相对值分别以每一方向的初始序号为基准。跨两个捕获点时，帧号从各自的文件起点计数。先按地址、端口和原始序号匹配 SYN，再查反方向的确认号。

| 课程帧 | 方向 | 标志 | 原始 Seq / Ack | 相对 Seq / Ack |
|---|---|---|---|---|
| #236 | 客户端 54502<br>→ 服务端 443 | SYN，0x002 | 0x7070ee8a / 无效 | 0 / 无效 |
| #237 | 服务端 443<br>→ 客户端 54502 | SYN, ACK，0x012 | 0x9481084f / 0x7070ee8b | 0 / 1 |
| #238 | 客户端 54502<br>→ 服务端 443 | ACK，0x010 | 0x7070ee8b / 0x94810850 | 1 / 1 |

<a name="fig-9-1"></a>

![图 9-1  三次握手的标志位、相对序号和确认号](figures/fig-9-1.png)

图 9-1  三次握手的标志位、相对序号和确认号

课程 tcp.stream == 15 中 #1177–1180 依次为 FIN+ACK、ACK、FIN+ACK、ACK，显示两个方向分别结束发送。tcp.stream == 28 的 #2121/#2125 交换 SACK Permitted 选项，#3161 被 TShark 标为 Fast Retransmission，TCP 载荷 536 B。在单连接对照抓包中， #1–3 完成握手，#14–16 的第二个 FIN 同时确认了第一个 FIN，说明常见四段终止流程可以合并为三段。

#### 四、实验思考题

**1.**　#236 的原始 Seq 为 0x7070ee8a，即 1886449290，Wireshark 相对值为 0。Flags 中 SYN 置 1，ACK 未置位，因此原始 Ack 字段不用于确认。

**2.**　#237 的原始 Seq 为 0x9481084f，即 2491484239，相对值为 0。原始 Ack 为 0x7070ee8b，即 1886449291，相对值为 1，确认客户端 SYN 消耗的一个序号。

**3.**　指导书本题标注“不做”。课程单端抓包的 #3161 带有快速重传标记，可核对其序号和 536 B 载荷。要定位原段何处丢失，还须有发送端发出、接收端缺少该区间的对应记录。

**4.**　指导书本题标注“不做”。需要双端证据才能把接收端发出的 ACK 与发送端所见结果逐个对应。

#### 五、实验中遇到的问题及其解决过程

握手、挥手和重传来自不同的 TCP 流，不能沿用同一个相对序号起点。我按 tcp.stream == 28 筛选。#3161 从 177613 起携带 536 B，覆盖 [177613, 178149)。#3162 的累计 ACK 仍为 177613，#3163 升至 178149，恰好越过这段数据。仅凭单端重复 ACK 无法确定原段在哪一跳丢失。

<a name="lab-10"></a>

### 10　实验六 UDP 与 TCP 对比

第 22 页　·　[逐帧字段](../delivery/frames/10.csv)　·　[返回目录](#index)

#### 一、实验目的

观察 UDP 长度字段和数据报边界，在同一隔离网络中对比 TCP 和 UDP 传送等量应用数据的开销，验证 ICMP Port Unreachable。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、隔离 veth 路由拓扑、Python 3 套接字程序、Wireshark 和 TShark 4.2.2、课程 udp.pcapng。

#### 三、实验过程与结果

在同一隔离链路向端口 5106 发送五份 1000 B 数据。TCP 收到 5000 B 字节流，UDP 收到五个数据报，内容均通过校验。统计客户端双向 TCP #1–16 和 UDP #17–21，排除 ARP 及错误探测 #22–23。表中开销百分比以 5000 B 为分母。

| 传输 | 帧数 | 应用数据 | IPv4<br>总长之和 | IPv4<br>开销 | 抓包 Ethernet<br>帧长之和 | 抓包 Ethernet<br>开销 |
|---|---|---|---|---|---|---|
| TCP | 16 | 5000 B | 5848 B | 848 B（16.96%） | 6072 B | 1072 B（21.44%） |
| UDP | 5 | 5000 B | 5140 B | 140 B（2.80%） | 5210 B | 210 B（4.20%） |

两个 SYN 段的 TCP 首部为 40 B，其余为 32 B。TCP 的 IPv4 开销为 16 × 20 + 2 × 40 + 14 × 32 = 848 B。UDP 的 IPv4 开销为 5 × (20 + 8) = 140 B。相差的 708 B 中，五个数据段各多 24 B，共 120 B。其余 588 B 来自握手 172 B、五个纯确认 260 B 和连接关闭 156 B。每帧另有 14 B 以太网首部。抓包未计 FCS、前导码和帧间隙。

#### 四、实验思考题

**1.**　UDP Length 包括首部和数据。课程 udp.pcapng #2 的 UDP Length 为 58 B，对应 8 B 首部加 50 B 应用数据。自抓 #17 的 1008 B 则由 8 B 首部与 1000 B 应用数据组成。

**2.**　自抓 #22 发送 16 B 至无人监听的 UDP 5107，#23 返回 ICMP Type 3、Code 3，引用的内层 IP/UDP 首部仍含目的端口 5107。TCP 的普通丢包由序号、ACK/SACK 和重传计时器处理。TCP 未监听端口一般以 RST 回应。TCP 还可接收并按类型处理网络层 ICMP 错误。

<a name="fig-10-1"></a>

![图 10-1  自抓 UDP 数据与 ICMP Type 3 Code 3](figures/fig-10-1.png)

图 10-1  自抓 UDP 数据与 ICMP Type 3 Code 3

**3.**　指导书中 6,822 B 含应用数据 5,000 B，开销 1,822 B（36.44%），包括首部、握手、关闭、纯 ACK 和重传。只扣除重传载荷 1,080 B，开销还剩 742 B。若去掉整个重传帧，还需计入首部和 ACK 变化。因缺少双端原包，我另测等量无重传流量，Ethernet 和 IPv4 开销分别为 1,072 B 和 848 B。

#### 五、实验中遇到的问题及其解决过程

现有 tcp.pcapng 与 udp.pcapng 的 SHA-256 相同，未含课程所述的 UDP 端口不可达示例。因此单独采集等量 TCP／UDP 数据传输和关闭端口探测，两类流量分别统计。TCP 可能合并或拆分应用写入，UDP 保留数据报边界。

<a name="lab-11"></a>

### 11　实验七 HTTP

第 23 页　·　[逐帧字段](../delivery/frames/11.csv)　·　[返回目录](#index)

#### 一、实验目的

使用 Wireshark 分析 HTTP/1.1 请求与响应、缓存验证、TCP 重组、嵌入对象及 Basic 认证。在五份课程抓包中，以 http、tcp.stream 和 tcp.reassembled_in 定位对应报文。实验一自抓用于核对同一资源的 200 和 304 响应。

#### 二、实验仪器与环境

Wireshark 和 TShark 4.2.2、WSL2 隔离 HTTP/1.1 服务、curl、课程五份 HTTP 抓包。

#### 三、实验过程与结果

| 场景 | 课程样例 | 定位 |
|---|---|---|
| 网页访问、基本请求与响应 | http-google-lab7.pcapng | #784/#785 DNS，#787 建立流 16，#801 GET，#820 302 |
| 条件 GET | HTTP条件GET-response交互-lab7.pcapng | #977/#988 首次 GET/200，#3303/#3310 条件 GET/304 |
| 长文件 | http-获取长文件-lab7.pcapng | #2764 GET，#2774/#2775/#2777/#2778 组成响应 |
| 嵌入对象 | lab7-5.pcapng | #862/#879 主文档，#976/#983、#991/#1024、#1050/#1195 图像请求及响应 |
| Basic 认证 | lab7-6.pcapng | #583/#593 初次 GET/401，#1876/#1883 带认证的 GET/200 |

另用 实验7-受控HTTP自抓.pcapng 在隔离服务重现上述五种交互，显示过滤器为 http。端口 18087 按 HTTP 解码。#4/#6 为 GET 和 302（Location: /cache）。#14/#18 返回资源及 ETag，#26 携带 If-None-Match: "lab-v1"，#28 返回 304。#36/#46 下载 5000 B，响应跨五个 TCP 段。#54/#58 的文档含两个 SVG。#69 从 44608 请求 a.svg，#71 从 44616 请求 b.svg。后发的 b 先完成（#73、#75），a 随后完成（#80、#82）。#90/#92 返回 401，#100/#104 带认证后返回 200。另测响应等待时，一组在发送首部前等待 250 ms，另一组让三个并发请求共用一个服务槽，三个首部依次完成。

<a name="fig-11-1"></a>

![图 11-1  课程样例长文件的 TCP 重组](figures/fig-11-1.png)

图 11-1  课程样例长文件的 TCP 重组

<a name="fig-11-2"></a>

![图 11-2  两个 SVG 请求并发，后发的 b.svg 先完成](figures/fig-11-2.png)

图 11-2  两个 SVG 请求并发，后发的 b.svg 先完成

#### 四、实验思考题

**1.**　#801 请求和 #820 响应均使用 HTTP/1.1。

**2.**　#801 的 Accept-Language 为 zh-Hans-CN,zh-Hans;q=0.5，优先简体中文（中国），其次简体中文，后一项权重为 0.5。

**3.**　样例客户端 IPv6 为 2001:da8:208:166:f453:de88:3686:d8c6，www.google.com.hk 服务器 IPv6 为 2a00:1450:4016:804::2004。

**4.**　#820 返回 302 Found，Location 给出后续跳转地址。

**5.**　#820 响应没有 Last-Modified 字段，Date 为 Thu, 21 Apr 2016 03:32:44 GMT，表示响应的生成日期。课程同组条件 GET 的 #988 有 Last-Modified，值为 Thu, 21 Apr 2016 05:59:01 GMT，归属于另一资源。

**6.**　#820 Content-Length 为 232 字节，即该重定向响应的正文长度。

**7.**　首个 GET #977 没有 If-Modified-Since。

**8.**　#988 明确返回资源内容。状态为 200 OK，Content-Length 为 371，展开响应可见 HTML 正文。

**9.**　第二次 GET #3303 有 If-Modified-Since，值为 Thu, 21 Apr 2016 05:59:01 GMT，同时有 If-None-Match: "173-530f8683140cb"。

**10.**　#3310 为 304 Not Modified，无实体正文，浏览器可复用已缓存版本。

<a name="fig-11-3"></a>

![图 11-3  课程样例条件 GET 和 304](figures/fig-11-3.png)

图 11-3  课程样例条件 GET 和 304

**11.**　对指定长文件 /wireshark-labs/HTTP-wireshark-file3.html 有一次 GET（#2764）。同一捕获还包含独立的 /favicon.ico GET（#2813），若按该次页面访问发往同一主机的 GET 计数则为两次。

**12.**　长文件 HTTP 响应使用四个带数据的 TCP 段，#2774、#2775、#2777、#2778。各段的 TCP 数据长度依次为 1460、1460、1460 和 483 字节，重组后为 4863 字节，包含响应首部与正文。

**13.**　对 #2764 的响应状态为 200 OK，重组后由 #2778 解码，Content-Length 为 4500。

**14.**　只有 #2774 含状态行。四段合计 4863 B，其中状态行和首部区共 363 B，正文 4500 B。Wireshark 在收齐最后一段的 #2778 显示整条响应。

**15.**　按主页面与两个图像资源计算，能直接读到四条明文 GET。主文档 #862 指向 128.119.245.12，Pearson 图像 #976 指向 184.87.225.201，封面 #991 和重定向后的 #1050 均指向 128.119.240.90。另有 #923 favicon 请求指向 128.119.245.12。Pearson 在 #983 重定向到 HTTPS，随后 #997 是同域名的 TLS Client Hello，加密后的 GET 无法从 HTTP 显示过滤器计数。

**16.**　可见首轮明文响应中，Pearson 的重定向响应 #983（9.041610 s）先于封面首个 GET #991（9.055969 s）。重定向后的两条连接存在活动时间重叠，Pearson 的 TLS 握手发生于 9.092894–9.182131 s，落在封面首轮 9.055969–9.287018 s 的请求与响应之间。抓包支持浏览器并发处理两个资源的连接，但 Pearson 正文处于加密连接，无法确认两个图像正文是否同时下载完成。

**17.**　#583 的初次 GET 对应 #593 的 401 Unauthorized，WWW-Authenticate 给出 Basic 认证方式与 realm。

**18.**　#1876 增加 Authorization: Basic 字段，其中是实验账号凭据的 Base64 编码。#1883 返回 200 OK，说明该请求通过认证。Base64 可以还原为原始数据，明文 HTTP 传输时无法保护凭据。

#### 五、实验中遇到的问题及其解决过程

Google 样例返回 302，Pearson 图像又跳转到 HTTPS。我只对可见的明文报文作判断。隔离实验中的两个 SVG 响应按相反顺序完成，若按帧号先后会配错对象。改用各自的 TCP 流和客户端端口，才把每个 GET 与正文正确关联。

<a name="lab-12"></a>

### 12　实验八 DNS

第 25 页　·　[DNS 事务判读](../network/review.py#L249)　·　[返回目录](#index)

#### 一、实验目的

用 nslookup 对照 Wireshark 中的查询类型、事务 ID、端口和应答资源记录。默认查询使用 WSL 配置的 10.255.255.254，显式服务器查询使用 8.8.8.8。课程指导书第 1–12 题涉及 HTTP，使用课程样例 lab8-1.pcapng 的 IETF 明文请求回答，另以实验一的受控自抓验证条件 GET。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、nslookup、Wireshark 和 TShark 4.2.2、课程 lab8-1、lab8-2、lab8-3 三份抓包。

#### 三、实验过程与结果

用 WSL 的 any 接口捕获 53 端口流量。分别查询 www.ietf.org 的 A、AAAA 和 ietf.org 的 NS 记录，再向 8.8.8.8 查询 www.tsinghua.edu.cn 的 A 记录。下表帧号属于实验8-DNS自抓.pcapng。

| 自抓帧对 | 查询名称与类型 | DNS 事务 ID | 响应 |
|---|---|---|---|
| #1/#2 | www.ietf.org / A（1） | 0x225a | 28.0.0.23 |
| #3/#4 | www.ietf.org / AAAA（28） | 0x4a10 | RCODE 0，Answer 数 0 |
| #5/#6 | ietf.org / NS（2） | 0xde22 | jill.ns.cloudflare.com、ken.ns.cloudflare.com |
| #7/#8 | www.tsinghua.edu.cn / A（1），显式 8.8.8.8 | 0xc921 | 28.0.0.29 |

默认查询的包在该 WSL 捕获点显示相同的源、目的 IP（10.255.255.254）。以反向 UDP 端口、事务 ID、问题名称与类型配对应答，得到当时的 28.0.0.23、28.0.0.29。这些值只描述该解析环境；Authority、Additional 中的服务器地址应另读。

在独立 DNS 服务中作四组对照。#1–2 返回 A 记录。#3–4 查询同名 AAAA，响应为 NOERROR 且答案为空，说明该名称存在但没有所求类型。#5–6 返回 NXDOMAIN，表示名称不存在。#7 只有查询。服务端确认收到请求后按设定不应答，客户端等待超时。

按指导书另存实验8-指定域名解析补抓.pcapng。帧 5、6 是 mit.edu 的 NS 查询与响应，返回八条 NS 记录。取课程样例中 dns2.ustb.edu.cn 的地址 202.204.48.8，指定该服务器查询 www.tsinghua.edu.cn，帧 9、10 的 UDP 端口为 32852→53 和 53→32852，本环境收到的地址为 28.0.0.29。

| 课程抓包 | 帧号 | 可复核结果 |
|---|---|---|
| lab8-1 | #1113/#1135，#1114/#1136 | IETF 的 A、AAAA 查询各有配对响应。AAAA Answer 包含 2400:cb00:2048:1::6814:55，与随后的 HTTP #1150 的目的 IPv6 一致。 |
| lab8-2 | #1005/#1007 | MIT NS 查询，解析器 202.204.48.6，UDP 55167→53 与反向 53→55167，事务 ID 0x0002。 |
| lab8-3 | #230/#231，#232/#233 | 向 202.204.48.8 查询清华网站，A Answer 中 CNAME 最终指向 166.111.4.100，AAAA Answer 中地址为 2402:f000:1:404:166:111:4:100。Additional 区的 202.112.0.3 和 202.112.0.5 对应 DNS 服务器。 |

<a name="fig-12-1"></a>

![图 12-1　指定域名补抓中的 DNS 查询与应答](figures/fig-12-1.png)

图 12-1　指定域名补抓中的 DNS 查询与应答

#### 四、实验思考题

**1.**　课程样例主文档请求 #1150 与重组响应 #1166 均使用 HTTP/1.1。

**2.**　#1150 的 Accept-Language 为 zh-Hans-CN,zh-Hans;q=0.5。

**3.**　样例中客户端 IPv6 为 2001:da8:208:166:6537:dc93:5e5d:40b，IETF 网站服务端 IPv6 为 2400:cb00:2048:1::6814:55。

**4.**　主文档响应为 200。

**5.**　#1166 的 Last-Modified 为 Mon, 25 Apr 2016 20:22:56 GMT。

**6.**　#1166 的 Content-Length 为 4165 字节，Content-Encoding 为 gzip，表示传输的压缩实体长度。

**7.**　#1166 有 200 OK、Content-Length 和实体数据，确认返回正文。响应由 #1162、#1163、#1165、#1166 重组。

**8.**　样例里的下一条可见 IETF GET #1170 请求 /css/ietf.js，对应 #1199 返回 200 OK，Content-Length 561，含 JavaScript 正文。样例只有一次对首页 / 的 GET。若题意为同一资源的第二次条件 GET，实验一同一资源的帧 #15/#17 显示 304 Not Modified，响应没有正文。

**9.**　对首页 #1150，状态码和状态短语为 200 OK。

**10.**　以 http.request.method == "GET" &amp;&amp; http.host == "www.ietf.org" 过滤，得到 13 条 GET。它们的目的地址均为 2400:cb00:2048:1::6814:55，包含首页、页面资源与 favicon。

**11.**　最初的 IETF GET #1150 对应 HTTP/1.1 200 OK（#1166）。

**12.**　样例 #1170 较 #1150 新增 Referer 和 Cookie，Accept 改为 JavaScript 相关类型。受控自抓中，同一资源的第二次 GET #15 增加 If-Modified-Since，触发 #17 的 304。

**13.**　指定域名补抓中，mit.edu 的 NS 查询和应答为 #5/#6，事务号 0xc58e，端口 44690→53、53→44690。向指定服务器查询 www.tsinghua.edu.cn 的 A 记录见 #9/#10，事务号 0x7faf，端口 32852→53、53→32852。两组查询的 UDP 目的端口和响应的源端口均为 53。

#### 五、实验中遇到的问题及其解决过程

WSL 查询链路在捕获点显示同源同目的的默认解析器地址和 28.0.0.x 应答，因此用源目的端口、事务 ID、查询名称配对，只报告该环境实测值。课程抓包另展开 Answer、Authority 和 Additional，避免将附加区的服务器地址混作网站地址。指导书第 1–12 题涉及 HTTP，报告分别说明 IETF 样例与受控条件请求。

<a name="lab-13"></a>

### 13　实验九 FTP

第 27 页　·　[FTP 会话判读](../network/review.py#L265)　·　[返回目录](#index)

#### 一、实验目的

通过 FTP 命令和 TCP 流识别控制与数据连接，计算被动模式端口，比较目录列表与文件的传输字节数和持续时间。对课程样例和隔离网络实测分别建立可复核的流与帧对应关系。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、两个隔离的 veth 网络端点、Wireshark/TShark 4.2.2、Python 3、pyftpdlib 1.5.9、Python ftplib 和教师提供的 lab9.pcapng。

#### 三、实验过程与结果

我按 227 回复的端口定位数据连接，累加服务端的 tcp.len，取首末载荷帧的时间差。有重传时，还要按序号去重并核对文件内容。

| 操作 | 控制流 | 数据流及端口 | 首末数据帧 | TCP 载荷 / 间隔 |
|---|---|---|---|---|
| LIST | 2 | 流 3，30078 | #695 至 #1445 | 546,783 B / 4.428071 s |
| RETR rfc959.txt | 12 | 流 13，30055 | #4059 至 #4357 | 147,316 B / 0.994574 s |

隔离实验由 192.0.2.201 匿名连接 192.0.2.202:21，依次执行 PWD、LIST、RETR sample.bin 和 QUIT。在同一个控制流 0 中，#16 的 227 广告 (117,48)，端口 117×256+48=30000，对应 LIST 数据流 1。#32 广告 (117,56)，端口 30008，对应 RETR 数据流 2。#20 和 #36 分别发出命令，#25 和 #159 均返回 226 Transfer complete。列表数据为 67 B，文件为 131,072 B，客户端逐字节比对通过，SHA‑256 为 59f410ae5e17962412e2aed4f815918f634932f2abf084f00bb638c4db017850。

<a name="fig-13-1"></a>

![图 13-1  隔离链路的两次 PASV 协商及 LIST、RETR 传输](figures/fig-13-1.png)

图 13-1  隔离链路的两次 PASV 协商及 LIST、RETR 传输

#### 四、实验思考题

**1.**　按首末载荷帧计算，文件用时 70.792599−69.798025=0.994574 s，目录用时 20.003809−15.575738=4.428071 s，合计 5.422645 s。若包括建连，流 13 从 #3991 至 #4377，历时 1.838227 s。

**2.**　两条课程样例控制流的服务器端口都是 TCP 21。客户端源端口由会话临时分配。

**3.**　课程样例中 LIST 数据更多，546,783 B 对比 RFC 文件 147,316 B。RETR 数据连接的远端服务器端口为 30055，LIST 为 30078。PASV 使用最后两个十进制数 p1×256+p2 计算端口，样例 #669 对应 (117,126)，#3989 对应 (117,103)。

#### 五、实验中遇到的问题及其解决过程

首次抓包中单段 TCP 载荷超过 7,240 B。我关闭两端 veth 的 TSO、GSO 和 GRO，再抓时分段变小，文件长度和 SHA-256 均未变。可见抓包位置和卸载设置会影响分段观测。样例的 LIST 与 RETR 分属两条控制会话，我分别按 PASV 回复定位数据流。

三题依据 lab9.pcapng 作答。受接入条件限制，未在校园 FTP 站点复测。

<a name="lab-14"></a>

### 14　实验十 SMTP 与 POP3

第 29 页　·　[多封邮件复测](../experiments/evidence/mail/public-summary.json)　·　[返回目录](#index)

#### 一、实验目的

在一条隔离链路上抓取 SMTP 投递与 POP3 收取，区分信封、消息首部和正文。通过同一 Message-ID 核对实际取回的邮件，比较发送端填写的 Date 与接收服务器记录的到达时刻。

#### 二、实验仪器与环境

WSL2 Ubuntu 24.04、两个隔离的 veth 网络端点、Wireshark/TShark 4.2.2、Python 3、aiosmtpd 1.4.4.post2、smtplib、poplib 和仅支持本实验命令的 POP3 服务程序。账号及口令为隔离测试所设。

#### 三、实验过程与结果

从 192.0.2.201 连接 192.0.2.202:25 并发送邮件，再连接同一服务端的 TCP 110 取件。SMTP 的 MAIL FROM 和 RCPT TO 提供信封地址。邮件内容在 DATA 后传输，服务器返回排队标识。POP3 登录后用 UIDL、LIST 查看唯一标识和大小，再用 RETR 1 下载。

| 阶段 | 对应帧 | 观察结果 |
|---|---|---|
| SMTP 信封 | #15–#18 | MAIL FROM、RCPT TO 各得到 250 |
| SMTP 内容与接收 | #19–#22 | DATA 后返回 354，传完内容后服务器 250 queued netlab-smtp-001 |
| POP3 登录 | #33–#37 | USER labmail，PASS 后返回 +OK logged in |
| POP3 列表与取件 | #38–#54 | UIDL 返回实验标识，LIST 和 RETR 均报告 415 八位字节，QUIT 正常结束 |

取回邮件的 Message-ID 为 &lt;netlab-smtp-001@lab-sender.test&gt;，与投递时一致。原始 SMTP DATA 中以点开头的一行按协议加点转义，取回后解析得到原正文。报文的发件端 Date 为 2026‑11‑12 01:00:00 UTC，实验接收端加入的 Received 为 2026‑11‑13 07:59:30 UTC。

为检验邮件数量和取件顺序的影响，在同一临时邮箱加入 3 封不同 Message-ID 的信（合计 843 B），按 3、2、1 逆序取回；逐封核对字节、点号行和 UIDL，重登后标识仍稳定。取不存在的编号时返回错误。单封会话可凭 Message-ID 对应收发；多封会话还须逐封比对 UIDL 和正文。　[三封邮件字节与 UID 核对](../experiments/evidence/mail/public-summary.json)

<a name="fig-14-1"></a>

![图 14-1  SMTP 信封命令、数据和排队结果](figures/fig-14-1.png)

图 14-1  SMTP 信封命令、数据和排队结果

<a name="fig-14-2"></a>

![图 14-2  POP3 会话的身份验证、列表和取件（测试口令已隐去）](figures/fig-14-2.png)

图 14-2  POP3 会话的身份验证、列表和取件（测试口令已隐去）

#### 四、实验思考题

**1.**　要回答历史账号 sendmemail 的口令，需要该会话的 POP3 登录报文。课程材料中缺少此报文，历史口令无法确定。隔离实验中，测试账号 labmail 的登录与服务器应答见帧 33–37，说明明文 POP3 会暴露认证字段。

**2.**　邮件 Date 反映发件端填写的消息创建时刻，不能单独证明投递时间。实测的发件端日期与实验服务器收到邮件并写入 Received 的时间不同。判断提交时间应以可信接收系统的入站记录或平台记录为准，并明确时区。

#### 五、实验中遇到的问题及其解决过程

首次运行中 SMTP 已接收邮件，Python 3.12 的 POP3 客户端因不支持 with 上下文而提前退出。改为显式打开连接，在 finally 关闭，并再次完整捕获。客户端恢复后，LIST 返回的 415 与实际取回字节数一致。LIST 长度的单位是八位字节，列表以十进制显示数量。

## 第三部分 网络开发

<a name="lab-15"></a>

### 15　实验一 Python Web 服务器

第 31 页　·　[Windows 排队记录](../experiments/evidence/web/queue.json)　·　[返回目录](#index)

#### 一、实验目的

用 Python socket 在 Windows 与 Linux 分别运行同一份 Web 服务器源码，观察 TCP 连接、HTTP 请求首部、响应状态、实体边界及浏览器渲染。验证简化实现对合法请求与异常输入的处理，并用 Python 标准库附加验证静态资源服务。

#### 二、实验仪器与环境

Windows 11、Python 3.13.13、curl.exe，以及 WSL2 Ubuntu 24.04.5、Python 3.12.3、curl。页面由无头 Chromium/Playwright 取证。服务器默认使用回环地址，不需在宿主机对外开启端口。

#### 三、实验过程与结果

基础测试在 Windows 执行 python -X utf8 -u http_server.py --port 17890，WSL 执行 python3 -X utf8 -u http_server.py --port 17891。两端由本系统的客户端各运行一次 verify_web_server.py --port 对应端口，检查服务端 X-Lab-Platform、状态行、Content-Length、实际接收字节数及连接关闭。两个独立进程使用相同源文件，校验 SHA-256 一致。Windows 浏览器经 WSL 的 localhost 转发另做 Linux 页面的显示验证。

| 组别 | Windows 与 Linux 的响应 |
|---|---|
| GET / 与 GET /missing | 均为 200 与 404，首页 Windows 793 B、Linux 790 B，缺失页均 19 B |
| HEAD / | 200，Content-Length 与各自 GET 相同，实际无实体 |
| POST / | 405，Allow: GET, HEAD，实体 16 B |
| 缺少、重复、值非法的 Host | 三种输入均为 400，每次返回 21 B |
| 错误请求行、字段格式、方法标记 | 三种输入均为 400 |
| 未知方法 | 501 |
| 无 Host 的 HTTP/1.0 GET、不可用版本 | 分别为 HTTP/1.0 200 和 505 |
| 扩展实验：排队 | 单线程与四线程下，第二个请求在 Windows 耗时 563.345 和 12.842 ms，在 Linux 耗时 554.967 和 2.935 ms。 |
| 扩展实验：超时 | 空闲连接超时返回 408，随后的正常 GET 返回 200。 |

两个系统各通过 13 项协议检查。GET 实收长度与声明一致，HEAD 只返回首部。在 Windows 课程网站目录执行 python -m http.server --bind 127.0.0.1 8080。页面、样式和 GIF 均返回 200，图标返回 404，主体仍可加载。另用 web_server.py 比较 1 个与 4 个工作线程，端口由系统分配。第一个请求最多等待约 550 ms 才补齐首部。若第二个请求先完成，则提前放行。两系统中只有四线程组能先完成第二个请求。各条件只测一次，主要观察完成顺序。　[Windows 计时](../experiments/evidence/web/queue.json)　[Linux 计时](../experiments/evidence/web-linux/queue.json)

<a name="fig-15-1"></a>

![图 15-1  Windows 服务响应](figures/fig-15-1.png)

图 15-1  Windows 服务响应

<a name="fig-15-2"></a>

![图 15-2  WSL Ubuntu 服务响应](figures/fig-15-2.png)

图 15-2  WSL Ubuntu 服务响应

#### 四、实验思考题

**1.**　为什么两个系统可以共用实现？ Python 的 socket 接口在两系统提供一致的 TCP 流语义。操作系统、Python 版本与时间由进程生成，结合 X-Lab-Platform 和各自服务端日志，可核对实际处理请求的进程。

**2.**　为什么必须按字节而非字符数计算长度？ HTTP 按八位组传输。页面采用 UTF-8，中文字符可以占多个字节，因此先编码，再计算 Content-Length。HEAD 的首部描述相应 GET 实体，实际不发送实体。

**3.**　HTTP/1.1 中 Host 的用途是什么？ Host 标识客户端希望访问的服务器地址或虚拟主机。本次服务器对缺少 Host、重复 Host 和非法字段值均返回 400。服务限定为教学用单连接请求处理，支持 GET/HEAD 和明确的错误响应。

#### 五、实验中遇到的问题及其解决过程

讲义 httpserver.py 的源字节采用 GBK，按 UTF-8 解释会报解码错误。重写为 UTF-8，并用 sendall 发送字节串。Windows 复用 7890 端口时出现 WinError 10048，改用 17890 与 17891。仅解析请求行会错误接受缺少或重复 Host 的 HTTP/1.1 报文，因此逐项核验字段名、字段值和方法语法，并分别检查 HEAD 与异常响应。

<a name="lab-16"></a>

### 16　实验二 Java UDP 组播

第 33 页　·　[独立序号对照](../experiments/evidence/multicast/public-sequence.json)　·　[返回目录](#index)

#### 一、实验目的

验证 Java 进程如何加入 IPv4 组播、在同组双向收发 UDP，以及接收端改入另一组时的应用层隔离。用网卡成员状态、程序日志和链路抓包交叉核验。

#### 二、实验仪器与环境

Windows JDK 17 编译器、WSL2 Ubuntu 24.04、QEMU 8.2.2 与 KVM、两台 Ubuntu 24.04 独立虚拟机、OpenJDK 17、Wireshark/TShark 4.2.2。两个客体有不同的实例 ID、MAC、IP 和独立内核实例，实验网卡通过 QEMU 的专用二层链路连接。另在三个 Linux 网络命名空间的虚拟局域网完成对照。

#### 三、实验过程与结果

启动独立客体 group-a、group-b，均使用实验接口 lab0。A 的地址为 10.77.0.11/24，MAC 为 52:54:00:11:00:0b；B 为 10.77.0.12/24，MAC 为 52:54:00:11:00:0c。接收进程在指定接口入组并输出 JOINED，另一端的发送进程选定接口，向 228.5.6.7:6789 发送 TTL 为 1 的数据报。表中前三行摘录两台客体的接收回显，后三行为同一物理宿主上双客体的另一轮序号对照。

| 测试 | 接收端组 | QEMU 链路帧 | 程序结果 |
|---|---|---|---|
| A → B | B 加入 228.5.6.7 | #15 IGMP 加组，#16 UDP | B 收到源 .11:6789，14 B，A-to-B-on-QEMU |
| B → A | A 加入 228.5.6.7 | #18–#19 IGMP 加组，#20 UDP | A 收到源 .12:6789，14 B，B-to-A-on-QEMU |
| A → B 阴性对照 | B 改入 228.5.6.8 | #22 IGMP 换组，#24 UDP 仍发往 .7 | B 等待 5,500 ms 后超时 |
| 序号 A → B | 239.255.79.8 | #17–#25 | 同组 9 包，含一个重复序号 |
| 序号 B → A | 239.255.79.8 | #29–#37 | 同组 9 包，含一个重复序号 |
| 异组 A → B | 239.255.79.9 | #43–#51 | 9 包发往 .8，B 收 0 包 |

<a name="fig-16-1"></a>

![图 16-1  双虚拟机链路的 IGMPv3 成员报告与 UDP 6789 数据](figures/fig-16-1.png)

图 16-1  双虚拟机链路的 IGMPv3 成员报告与 UDP 6789 数据

在三个命名空间中，A 发送时同组 B 收到、异组 C 超时。A、C 都加入 .7 后，二者均收到 B 的同一条 16 B 消息。另一次单机单接口实验设置 TTL=0，按 1、0、1、2、3、4、5、6、7 发送。同组收到 9 条、共 8 个不同序号，异组在 1 s 内收到 0 条。　[独立序号对照（同组／异组）](../experiments/evidence/multicast/public-sequence.json)

#### 四、实验思考题

**1.**　IGMPv3 成员报告的 IPv4 目的地址为 224.0.0.22，具体加入哪个组在 Group Record 中，例如 #15 的组地址是 228.5.6.7。UDP 数据则直接发给 228.5.6.7，源和目的端口均为 6789。

**2.**　#16、#20 的 UDP Length 均为 22 B，其中 8 B 为首部、14 B 为应用负载。#24 负载为 28 B，UDP Length 为 36 B。Java 以实际收到的数据报偏移和长度解码，因此没有尾部空字节。

**3.**　同一链路内，接收应用能否收到消息与其选择的组和网卡相关。异组测试中链路能观察到数据报，但 B 的应用超时。三个命名空间使用的 Linux bridge 关闭了 IGMP snooping，这组结果验证的是接收端的组成员过滤。

#### 五、实验中遇到的问题及其解决过程

课程样例固定等待三次接收，异组或消息不足时会一直阻塞。我将接收端绑定到实验网卡，按实际负载长度解码，并设置 5.5 s 超时。两台虚拟机同组时能双向收发，异组时按时退出。该结果仅覆盖虚拟链路，验证校园网还需在两台物理机上分别记录入组和收发情况。

<a name="lab-17"></a>

### 17　实验三 Java HTTP 吞吐量与延迟测量

第 34 页　·　[40 次下载](../network/evidence/shaping/measurements.jsonl)　·　[返回目录](#index)

#### 一、实验目的

复现课程原始 Java 样例，区分真实 HTTP 请求的首部可读耗时、首个实体字节可读耗时和完整响应耗时。用同一响应实读字节测量应用层吞吐量，并在已知限速的隔离链路计算相对参考速率的利用率。

#### 二、实验仪器与环境

Windows 11、JDK 17.0.12、Python 3 本地 HTTP/1.1 对照服务和三个真实 HTTP 站点。已知瓶颈的限速对照使用 WSL2 Ubuntu 24.04.5、OpenJDK 17.0.21、iproute2 6.1.0，以及隔离的两个网络命名空间和一对 veth。

#### 三、实验过程与结果

运行课程原例 HttpDemo 与 HttpTest，分别输出 8.4433 B/ms、91 ms 和 Infinity。91 ms 覆盖原例读取响应的过程。为区分实读字节与声明长度，测量程序使用 System.nanoTime()，在一次 GET 中读取状态、首部及实体，保留跳转的 Location。日志中的 headerBytes 取自 Content-Length，表示声明的实体长度，readBytes 表示实读实体长度。

<a name="fig-17-1"></a>

![图 17-1  课程原例输出。左为吞吐量，右为延迟和原公式的 Infinity](figures/fig-17-1.png)

图 17-1  课程原例输出。左为吞吐量，右为延迟和原公式的 Infinity

| GET 目标 | 成功数 | 状态 | 实读正文<br>（B） | 首个正文字节<br>中位数（ms） | 总耗时范围<br>（ms） | 吞吐中位数<br>（Mbit/s） |
|---|---|---|---|---|---|---|
| 本地文件 | 3/3 | 200 | 1,048,576 | 3.581 | 4.527–95.483 | 1,698.339 |
| 百度首页 | 5/5 | 200 | 2,381 | 42.749 | 30.264–60.445 | 0.424531 |
| IETF 入口 | 3/3 | 301 | 167 | 1,090.678 | 455.532–3,961.800 | 0.001225 |
| 微软检测 | 5/5 | 200 | 22 | 441.526 | 436.280–458.826 | 0.000399 |

IETF 返回 Location: https://www.ietf.org/。表中 167 B 是该 301 响应的实体，未继续计入 HTTPS 下载。三个外部路径未给定可核验的瓶颈速率，原始日志将利用率记录为 N/A。

再用 verify_shaped_link.sh 在 veth 服务端发出方向分别设置 10 与 20 Mbit/s TBF，使用相同 8 MiB 固定文件，各发五次 HTTP GET。每次核验 200、Content-Length=8388608 和 8,388,608 B 实读数据，保存整形器前后的配置与统计。表中前两行是单服务测量。配对试验沿用同一客户端和文件，逐轮交替限速并校验 SHA-256。两种服务各测 10 对，共 40 次。40／80 Mbit/s 档另测 4 次，单列作补充。　[40 次正式样本](../network/evidence/shaping/measurements.jsonl)　[40／80 档原始样本](../network/evidence/custom-rates/measurements.jsonl)

| 服务与限速 | 完整响应 | 完整耗时中位数 | 实体吞吐量中位数 | 吞吐量／限速 |
|---|---|---|---|---|
| 单服务 10 Mbit/s | 5/5 | 7,017.506 ms | 9.563065 Mbit/s | 95.631% |
| 单服务 20 Mbit/s | 5/5 | 3,509.880 ms | 19.119988 Mbit/s | 95.600% |
| 课程服务 10 Mbit/s | 10/10 | 7,054.212 ms | 9.5133 Mbit/s | 95.13% |
| 参考服务 10 Mbit/s | 10/10 | 7,056.234 ms | 9.5106 Mbit/s | 95.11% |
| 课程服务 20 Mbit/s | 10/10 | 3,547.666 ms | 18.9163 Mbit/s | 94.58% |
| 参考服务 20 Mbit/s | 10/10 | 3,543.417 ms | 18.9390 Mbit/s | 94.70% |
| 课程服务 40 Mbit/s | 1/1 | 1,807.992 ms | 37.1179 Mbit/s | 92.79% |
| 参考服务 40 Mbit/s | 1/1 | 1,796.531 ms | 37.3547 Mbit/s | 93.39% |
| 课程服务 80 Mbit/s | 1/1 | 925.927 ms | 72.4775 Mbit/s | 90.60% |
| 参考服务 80 Mbit/s | 1/1 | 923.417 ms | 72.6745 Mbit/s | 90.84% |

每轮先算高档与低档的吞吐量之比，再取 10 对的中位数。课程服务为 1.9877（1.9678–1.9940），参考服务为 1.9902（1.9465–1.9944）。40／80 档每种服务只有一对，无法估计波动范围。　[整形器参数](../network/evidence/shaping/shaper.json)

<a name="fig-17-2"></a>

![图 17-2　10／20 Mbit/s 限速下的同轮配对，每种服务 10 对](figures/fig-17-2.png)

图 17-2　10／20 Mbit/s 限速下的同轮配对，每种服务 10 对　[原始统计图](../delivery/图表/17-限速配对.png)　[绘图数据](../delivery/图表/figure-data.json)

#### 四、实验思考题

**1.**　原程序为何输出 Infinity？连接超时的缺省值为 0，表示未设置上限。原公式以此为分母，又从另一连接获取 Content-Length，所得结果无法表示链路利用率。

**2.**　本次的延迟和吞吐量如何定义？ headersMs 从请求开始计至状态及首部可读，firstBodyMs 计至首个实体字节可读，totalMs 计至读完整个响应。它们是客户端观测，包含客户端处理、网络与服务开销。实体吞吐量（Mbit/s）为字节数 × 8 ÷ 完整耗时（秒）÷ 10⁶。另以 512 B 正文设置 180 ms 首部等待，未配置与配置等待时首个正文字节分别于 60.816、367.221 ms 到达。读数包含当轮调度与应用处理。　[首部等待对照](../experiments/evidence/http-delay/result.json)

**3.**　怎样解释测得的比例？表中分母是 TBF 配置的速率，分子是实收实体字节换算出的速率。单服务五次测量中，两档均约为 95.6%，8 MiB 的完整耗时中位数由 7,017.506 降至 3,509.880 ms。10 Mbit/s 轮队列新增 43 次丢弃，20 Mbit/s 轮无新增。单凭吞吐与队列总量，不能分摊协议开销、调度和重传各占多少。

#### 五、实验中遇到的问题及其解决过程

批测曾在第三次读取首部超时后中止。我改为分别记录每次请求的结果，再继续下一次。回环测试把第二次响应推迟 7.5 s，超过 6 s 时限，第三次仍成功。未声明长度时，客户端读至连接关闭，实收 512 B。另一次虽返回 200，声明 512 B 却只收到 256 B，故判为截断，不计算吞吐量。大文件发送时限由 3 s 单独调至 30 s 后，双服务 40 次响应均完整。　[回环复测记录](../experiments/evidence/http-delay/mixed.jsonl)

<a name="fig-17-3"></a>

![图 17-3　初次批测中断时的回显。第 2 次请求返回 200，随后读取响应首部超时](figures/fig-17-3.png)

图 17-3　初次批测中断时的回显。第 2 次请求返回 200，随后读取响应首部超时

| 批次与位置 | 日志摘录及核对结果 |
|---|---|
| 初次批测，第 3 次 | java.net.SocketTimeoutException: Read timed out<br>堆栈经过 HttpClient.parseHTTPHeader 与 HttpURLConnection.getResponseCode。 |
| 修复后，同一目标 | 5 次均返回 HTTP 200，声明与实读长度均为 22 B，完整耗时中位数为 441.627 ms。 |
| 回环原测（6 s） | 第 1、3 次均为 200，实读 17 B。第 2 次首部超时。程序完成三次后以状态码 1 退出，保留批次失败信息。 |
| 回环复测（600 ms） | 第 1、3 次各读到 512 B。第 2 次约 611.2 ms 后记录超时，吞吐量留空。两批都验证了失败后仍可继续。 |

两组测试中，第二次请求超时后，第三次均成功

| 回环批次 | 第 1 次请求 | 第 2 次请求 | 第 3 次请求 |
|---|---|---|---|
| 原测<br>时限 6 s | 成功<br>44.512 ms | 首部超时<br>未记录耗时 | 成功<br>3.796 ms |
| 复测<br>时限 600 ms | 成功<br>103.370 ms | 首部超时<br>611.200 ms | 成功<br>5.057 ms |

图 17-4　回环测试中两批请求的先后次序与单次总耗时

数据来源　实验 17 的《受控超时与继续测量》和 HTTP 延迟实验逐次日志（mixed.jsonl）。<br>计时说明　原测的 7.5 s 是服务端设定的等待时间。复测的总耗时按毫秒保留三位小数。

<a name="lab-18"></a>

### 18　实验四 Streamlit 应用

第 38 页　·　[双浏览器记录](../experiments/evidence/iris/browser/public-checks.json)　·　[返回目录](#index)

#### 一、实验目的

运行课程提供的两个 Streamlit 应用，通过浏览器与 AppTest 核对交互输入、脚本重跑和页面结果，观察 KNN 分类器的参数和特征输入如何影响预测。

#### 二、实验仪器与环境

Windows 11、Python 3.13.13、独立虚拟环境，Streamlit 1.67.0、pandas 3.1.1、scikit-learn 1.9.1。两份运行源码与课程提供的 app.py、app2.py 哈希一致。浏览器证据采集于无头 Chromium，程序级复核使用 Streamlit AppTest。

#### 三、实验过程与结果

创建虚拟环境后安装 requirements.txt。分别运行 python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true 和对应的 app2.py。分类程序用 8502。早期补测端口为 18502，12 月 2 日双会话运行时系统分配了 65252。两程序的 /_stcore/health 均返回 200 OK 和 ok。

| 应用 | 输入 | 结果与证据 |
|---|---|---|
| 平方 | 浏览器滑块 8 | 页面显示 64 |
| 平方 | AppTest 滑块 7、12 | 分别显示 49、144 |
| Iris | 浏览器 K=3，(5.0, 3.0, 1.5, 0.2) | 预测 setosa，准确率 100.00% |
| Iris | 浏览器 K=5，(5.0, 3.0, 6.9, 0.2) | 预测 virginica，准确率 100.00% |
| Iris | AppTest K=5，(6.5, 3.0, 5.8, 2.2) | 预测 virginica，准确率 100.00% |
| Iris 双浏览器 A | K=3，默认输入；随后 K=1 | 两次均为 setosa；B 操作后 A 保留原输入 |
| Iris 双浏览器 B | K=5，花瓣长 6.9 cm、宽 2.5 cm | virginica；A 再改 K 时 B 五个控件和结果保持 |

Iris 输入依次为花萼长、花萼宽、花瓣长、花瓣宽，单位 cm。同时改变 K 和花瓣长度，无法分辨哪个变量改变了预测。我在 AppTest 中固定输入 (5.0, 3.0, 1.5, 0.2)，仅改变 K。取 1、3、15 时均预测为 setosa。三个模型在固定测试集上均答对 30/30，不能据此区分优劣。两个 Edge 进程连接同一服务时，一侧改变 K，另一侧的输入与预测保持不变。另用独立页面比较两个系统的排队时间，差值可由实验 15 的日志复算。　[双浏览器控件与类别](../experiments/evidence/iris/browser/public-checks.json)

<a name="fig-18-1"></a>

![图 18-1  浏览器验证输入 8 后显示平方 64](figures/fig-18-1.png)

图 18-1  浏览器验证输入 8 后显示平方 64

<a name="fig-18-2"></a>

![图 18-2  Iris 浏览器选择 K=5，输出 virginica](figures/fig-18-2.png)

图 18-2  Iris 浏览器选择 K=5，输出 virginica

#### 四、实验思考题

**1.**　滑块如何更新结果？ 浏览器将输入传给 Streamlit 进程，脚本随交互重新执行，st.slider 返回当前值，随后渲染新的平方、准确率或预测结果。

**2.**　KNN 如何得到类别？ KNeighborsClassifier 基于训练样本的特征距离选择邻居，以邻居标签决定类别。页面按 K 训练，再根据四个用户输入预测一个样本。改变 K 并不保证测试准确率或预测类别必然改变。

**3.**　准确率 100% 适用于哪些数据？程序用 test_size=0.2、random_state=42 将 150 个样本划分为 120 个训练样本和 30 个测试样本。界面准确率衡量这 30 个样本的分类表现。三个 K 值对给定四特征输入均预测 setosa，是另外一次单样本对照。

#### 五、实验中遇到的问题及其解决过程

最初环境未安装 Streamlit，在独立虚拟环境内安装并锁定依赖。使用浏览器直接点击滑块辅助输入时，滑轨会截获鼠标事件。改用聚焦后按方向键，并等每次重跑结束再进行下一次操作。核对截图和浏览器快照中的 K=5、花瓣长度 6.9 及 virginica 后，再以 AppTest 的另一组输入验证预测功能。

## 第四部分 ns-3 网络仿真

<a name="lab-19"></a>

### 19　选做实验 三节点 Wi-Fi 仿真

第 40 页　·　[固定速率对照](../experiments/wireless/rate_control/README.md)　·　[返回目录](#index)

#### 一、实验目的

在 WSL2 中按指导书搭建三节点 802.11n Ad-hoc 网络，验证 UDP Echo 收发，使用 tcpdump 和 Wireshark 解析模拟抓包，再通过 NetAnim 检查节点布局与报文时序。对比冷启动与预热地址解析缓存的结果，解释首次通信开销。

#### 二、实验仪器与环境

Windows 11 宿主机，WSL2 Ubuntu 24.04.5 LTS。两条件对照使用 ns-3.48，三条件配对使用 ns-3.41。两节点广播在两套环境分别验证，后者按接口要求将 RSS 参数声明为 double。构建、可视化和抓包分析工具包括 GCC 13.3.0、CMake 3.28.3、Ninja 1.11.1、Qt 5.15.13、NetAnim 3.110、tcpdump 4.99.4 和 Wireshark/TShark 4.2.2。图形证据采集于 WSL 独立的 Xvfb 显示。

#### 三、实验过程与结果

先运行 hello-simulator、first 和 wifi-simple-adhoc-grid。first 的 1,024 B 请求得到回显。网格示例显式指定 sourceNode=9、sinkNode=0，节点 0 收到节点 9 发出的数据。

指导书另列的 wifi-simple-adhoc 使用两节点 802.11b。广播测试参数为 rss=-80、packetSize=1000、numPackets=1、phyMode=DsssRate1Mbps。终端输出 Received one packet!；两个接口各捕获一帧。10.1.1.2:49153 向 255.255.255.255:80 广播 1,000 B 数据，UDP 长度 1,008 B，接收端 Radiotap 信号为 −80 dBm。独立运行的接收端在帧 1 再次记录到 UDP 长度 1008 B、信号 −80 dBm，应用收到一次回调。以下三节点实验改用 802.11n，地址和位置见表。

| 节点 | IPv4 地址 | 坐标 | 用途 |
|---|---|---|---|
| 0 | 192.168.1.1 | (0, 0) m | UDP Echo 客户端 |
| 1 | 192.168.1.2 | (10, 0) m | UDP Echo 服务端，端口 9 |
| 2 | 192.168.1.3 | (20, 0) m | 同一信道的旁观节点 |

<a name="fig-19-1"></a>

![图 19-1  NetAnim 中按指导书摆放的三个无线节点](figures/fig-19-1.png)

图 19-1  NetAnim 中按指导书摆放的三个无线节点

两组实验的节点位置和网段相同。ns-3.48 的两条件实验用 GridWidth=3，仿真 15 s。预热时先在端口 9001 交换 64 B 数据。ns-3.41 的三条件实验用 ListPositionAllocator 逐点指定相同坐标，仿真 8 s，seed=1，run 取 1、2。两版均在第 2–6 秒各发送一次 1,024 B Echo 至端口 9。三条件实验以正文前 4 B 标识序号，匹配 TX 与 RX。

| 条件 | 发出/收到 | 首包 RTT | 第 2–5 包 RTT | 节点 0/1/2<br>抓包帧数 |
|---|---|---|---|---|
| 两条件对照 · 冷启动 | 5/5 | 10.716 ms | 0.472–0.488 ms | 26 / 26 / 26 |
| 两条件对照 · UDP 预热 | 5/5 | 0.480 ms | 0.472–0.488 ms | 30 / 30 / 30 |
| 三条件配对 1 · 冷启动 | 5/5 | 6.756 ms | 0.472–0.488 ms | 26/26/26 |
| 三条件配对 1 · UDP 预热 | 5/5 | 0.480 ms | 0.472–0.488 ms | 30/30/30 |
| 三条件配对 1 · 仅 ARP | 5/5 | 2.920 ms | 0.472–0.488 ms | 20/20/20 |
| 三条件配对 2 · 冷启动 | 5/5 | 14.916 ms | 0.472–0.488 ms | 26/26/26 |
| 三条件配对 2 · UDP 预热 | 5/5 | 0.480 ms | 0.472–0.488 ms | 30/30/30 |
| 三条件配对 2 · 仅 ARP | 5/5 | 2.920 ms | 0.472–0.488 ms | 20/20/20 |

ns-3.48 冷启动时，客户端 #1–2、#6–7 是两次 ARP 解析，#4、#9 为首对正式 Echo。预热时 #4、#9 使用端口 9001，#11、#13 才是首对正式 Echo。两次仿真各有 5 条 192.168.1.1 → 192.168.1.2 的端口 9 请求及 5 条应答。UDP 长度均为 1,032 B，tcpdump 与 TShark 的计数和方向一致。

[图 19-2](#fig-19-2) 分别取序号 0 的 RTT 和序号 1–4 的中位数。两轮冷启动首包为 6.756、14.916 ms，六组后四包中位数为 0.480–0.482 ms。

<a name="fig-19-2"></a>

![图 19-2　同一仿真配置下，三个预热条件各运行两轮](figures/fig-19-2.png)

图 19-2　同一仿真配置下，三个预热条件各运行两轮　[原始统计图](../delivery/图表/19-无线RTT.png)　[绘图数据](../delivery/图表/figure-data.json)

#### 四、实验思考题

**1.**　首次 Echo 为什么更慢？在 ns-3.48 的两组抓包中，冷启动时先后发生两次 ARP 解析，首包用了 10.716 ms，预热后为 0.480 ms。换到 ns-3.41，仅预填 ARP 后仍需 2.920 ms。地址解析只能解释部分差距。

**2.**　抓包时间差为何与应用 RTT 不同？ 在 ns-3.48 中，客户端第 4、9 帧相隔 8.576 ms。应用的 10.716 ms 还包括发帧前的等待和协议栈处理。在 ns-3.41 的第一轮中，同一个首包的应用 RTT 为 6.756 ms，无线接口两帧相隔 5.616 ms。

**3.**　旁观节点为何也有正式流的抓包？ 三个接口都启用了无线抓包，节点 2 可以听到同信道的帧。只有节点 0、1 的 IP、端口和回调对应本次 Echo 会话。对照时按相同序号匹配收发回调。　[冷 1](../experiments/evidence/wifi/cold/callbacks.csv)　[流量 1](../experiments/evidence/wifi/traffic-warm/callbacks.csv)　[仅 ARP 1](../experiments/evidence/wifi/arp-only/callbacks.csv)　[冷 2](../experiments/evidence/wifi/run2-cold/callbacks.csv)　[流量 2](../experiments/evidence/wifi/run2-traffic-warm/callbacks.csv)　[仅 ARP 2](../experiments/evidence/wifi/run2-arp-only/callbacks.csv)

#### 五、实验中遇到的问题及其解决过程

指导书用 PyViz 和 VcXsrv 显示拓扑。本实验使用 C++ 场景、NetAnim 与私有 Xvfb，避免占用 Windows 主屏。NetAnim 3.110 可直接读取原始节点坐标，但无线报文引用 pr/wpr 需兼容展开。prepare_netanim.py 从冷启动的 26 个发送引用和 52 个接收引用生成 52 条 wp，逐项核对了发收节点、可用的首末比特时间及协议元数据。回放中筛选节点 0:1 和 UDP 后得到 10 条双向正式事件。[图 19-3](#fig-19-3) 显示筛选后的双向事件。

<a name="fig-19-3"></a>

![图 19-3  节点 0 与 1 的 UDP 事件](figures/fig-19-3.png)

图 19-3  节点 0 与 1 的 UDP 事件

#### 补充实验　无线首包时延与速率选择

仅预填 ARP 时，首包 RTT 为 2.920 ms。先交换一次 UDP 后，首包 RTT 为 0.480 ms。两种条件下地址都已解析，我把首包多出的 2.440 ms 按收发时刻拆成四段。

我按序号 0 找到首个正式请求和应答。以应用发送时刻 2.000000 s 为起点，仅预填 ARP 取两端第 1、3 帧，UDP 预热取第 11、13 帧。两轮的四个时刻相同，单位为 μs。

| 预热条件 | 客户端发 | 服务端收 | 服务端发 | 客户端收 |
|---|---|---|---|---|
| 仅预填 ARP | 10 | 1,400 | 1,530 | 2,920 |
| 先交换 UDP | 10 | 188 | 302 | 480 |

<a name="fig-19-4"></a>

![图 19-4　按应用回调和两端无线接口的时间戳分解首包往返时间](figures/fig-19-4.png)

图 19-4　按应用回调和两端无线接口的时间戳分解首包往返时间

发帧前两组都等了 10 μs。去程和回程各相差 1,212 μs，合计 2,424 μs，占总差值的 99.34%。余下 16 μs 来自服务端收发间隔。Radiotap 中，两组请求与应答的调制与编码方案（MCS）索引分别为 0 和 7。

#### 固定速率对照

为判断速率选择的影响，我在 ns-3.41 中保留原来的节点位置、1,024 B 负载和发包时刻。固定 seed=1，每个运行编号（1–10）分别测试三种速率策略和两种预热条件。60 次仿真共收到 300 个应答。下表取同一编号的首包 RTT，以仅预填 ARP 减去先交换 UDP。

| 数据帧速率策略 | 仅预填 ARP | 先交换 UDP | 10 对差值中位数 |
|---|---|---|---|
| 默认自适应 | 2.920 ms | 0.480 ms | +2,440 μs |
| 固定 HtMcs0 | 2.920 ms | 2.912 ms | +8 μs |
| 固定 HtMcs7 | 0.480 ms | 0.488 ms | −8 μs |

固定速率后，去程、服务端收发和回程在同一档内都相等。剩余差异出现在发帧前。HtMcs0 下，应用发送至首帧出现分别要等 10 和 2 μs。HtMcs7 下分别为 10 和 18 μs，因而差值改变了符号。

默认策略用 IdealWifiManager，固定速率改用 ConstantRateWifiManager。固定后，两种预热条件的差值从 2,440 μs 缩至 +8 或 −8 μs。结合抓包中的 MCS，速率选择能解释大部分差异。试验同时更换了速率管理器，无法单独估计其他 MAC 机制的作用。

每档 10 对差值均相同。默认策略前两轮的抓包和回调与原记录逐字节一致，说明本配置可以复现。真实无线链路还会受干扰、距离和竞争影响。

[仿真参数与步骤](../experiments/wireless/rate_control/README.md)　　　[300 对 Echo 记录](../experiments/evidence/wifi-rate-control/packets.csv)　　　[按速率汇总](../experiments/evidence/wifi-rate-control/summary.json)　　　[逐包复核脚本](../experiments/wireless/rate_control/verify.py)

<a name="discussion"></a>

## 综合讨论与结论

### 沿一次跨网段下载核对转发和交付

我先用 dig 查询 files.course.test，再把返回的 IP 地址交给 Java 客户端。两端抓包各自从第 1 帧编号。为确认路由器两侧看到的是同一条连接，我先比对四元组、初始序号和 IP 标识，再检查正文摘要。　[双端抓包与计算方法](../delivery/README.md)

| 过程 | 定位依据 | 两端抓包与应用日志 |
|---|---|---|
| 寻找网关 | 客户端 #1–2 | 客户端先获取网关 192.0.2.1 的 MAC 地址。 |
| 查询名称 | 客户端 #3–4 | DNS 事务号 0x79f7，A 记录为 198.51.100.2。 |
| 匹配连接 | 两侧 #5–7 | 192.0.2.2:50526 → 198.51.100.2:8081。首个 SYN 原始序号为 407005766，IP 标识为 0x7189。 |
| 核对转发 | 两侧 #5 | 四元组、序号和 IP 标识相同。源、目的 MAC 均改变，TTL 由 64 降至 63。 |
| 请求文件 | 客户端 #8、#10 | GET /payload.bin 的 Host 为 198.51.100.2:8081。第 10 帧出现 HTTP/1.1 200 OK。 |
| 核对正文 | 两侧 #75 与 Java 日志 | 两端各用 46 个带载荷的 TCP 段重组响应。正文 65,536 B，SHA-256 与客户端实读结果一致。 |

### 首部可读与正文收齐的时间差

这次下载中，Java 在 36.445 ms 读到首部，44.482 ms 收齐正文，相隔 8.037 ms。实验 05 的另一条连接在 GET 后 4.176 ms 出现状态行，89 B 正文又过了 48.754 ms 才到齐。两次实验的环境和文件不同，各自的首部到达时间都不能代表下载完成时间。

### 无线首包的计时起点

实验 19 的首轮冷启动中，应用在 2.000000 s 发出请求，客户端网卡在 2.001140 s 记录到 UDP 帧，2.006756 s 收到应答。按抓包相减为 5.616 ms，按应用回调相减为 6.756 ms。相差的 1.140 ms 正是发帧前的等待。

冷启动的两轮首包分别用了 6.756 和 14.916 ms，后四包的中位数却同为 0.482 ms。评价首次访问时应从应用发起请求开始计时，保留首包。比较持续传输时，应把首包单列，并像实验 17 那样固定文件大小、核对接收字节数，再计算有效吞吐量。

[返回实验目录](#index)　·　[逐题证据与源码](../course/README.md)　·　[查阅 PDF](report.pdf)
