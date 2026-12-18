# 图表与证据

[公开报告](../docs/report.pdf) · [在线正文](../docs/report.md) · [按题号查阅](../course/README.md) · [汇总数据](复核数据/复核结果.json) · [复算源码](../tools/make_report_evidence.py)

## 图表与记录的对应关系

| 报告位置 | 可直接查阅的材料 | 数据范围 |
|---|---|---|
| [01–04，路由与交换](../docs/report.md#lab-01) | [交换机探测失败](../docs/report.md#fig-2-2) · [RIP 路由与回显](../docs/report.md#fig-3-3) | 模拟器截图与配置判读，未提供课堂虚拟机 |
| [05–14，协议分析](../docs/report.md#lab-05) | [六份抓包的 51 帧记录](frames/README.md) · [多封邮件对照](../experiments/evidence/mail/public-summary.json) | 摘录只保留计算所需字段，原文件摘要随表给出 |
| [15，服务端请求排队](../docs/report.md#lab-15) | [Windows](../experiments/evidence/web/queue.json) · [Linux](../experiments/evidence/web-linux/queue.json) | 单工作线程与四工作线程各测一次，比较完成顺序 |
| [16，组播](../docs/report.md#lab-16) | [双虚拟机抓包截图](../docs/report.md#fig-16-1) · [单机序号对照](../experiments/evidence/multicast/public-sequence.json) | 两组拓扑和 TTL 不同，分开判断 |
| [17，HTTP 计时](../docs/report.md#lab-17) | [截断](../experiments/evidence/http-delay/truncated.jsonl) · [未声明长度](../experiments/evidence/http-delay/unknown.jsonl) · [超时与继续测量](../experiments/evidence/http-delay/mixed.jsonl) | 服务器返回 200 后仍须核对长度，截断时不计算吞吐 |
| [18，会话状态](../docs/report.md#lab-18) | [双浏览器对照](../experiments/evidence/iris/browser/public-checks.json) | 检查一侧修改控件时另一侧的输入和预测 |
| [19，无线仿真](../docs/report.md#lab-19) | [首包分段](复核数据/19-首包四时刻.csv) · [固定速率](../experiments/evidence/wifi-rate-control/packets.csv) | 原始两轮与速率对照分别统计 |

## 实验 05　读到状态行与收齐正文

以第 4 帧 GET 为起点，第 6 帧出现 HTTP 200 状态行，第 8 帧收齐正文。分别相减得到 4.176 ms 和 52.930 ms。[三个时刻](复核数据/05-HTTP相对时刻.csv)只保留原记录的帧号与相对纳秒数，可核算时间差。两者相差 48.754 ms。[第 15 页对应的五帧](frames/05.csv)还列有另一次条件请求和 304 响应。

<a name="download"></a>

## 综合讨论　一次跨网段下载

隔离网络中，先用 dig 查询 files.course.test，再将所得地址传给 Java 客户端。两侧帧号独立计数。[客户端抓包](../network/evidence/netpath/client-path.pcap) · [服务端抓包](../network/evidence/netpath/server-path.pcap) · [解析结果](../network/evidence/netpath/dns-answer.txt) · [客户端日志](../network/evidence/netpath/java.json)

| 观察点 | 帧号 | 核对方法 |
| --- | --- | --- |
| 客户端 | 1–4 | ARP 请求查询网关 192.0.2.1。DNS 事务 0x79f7 的 A 记录为 198.51.100.2。 |
| 两侧 | 各自第 5 帧 | 同时比对四元组、原始序号 407005766 和 IP 标识 0x7189。转发后 TTL 从 64 变为 63。 |
| 客户端 | 8、10、75 | 第 8 帧为 GET，第 10 帧已有状态行。第 75 帧收齐 65,536 B 正文，两端重组后的 SHA-256 均与 Java 记录一致。 |

<a name="rates"></a>

## 实验 17　相同文件在两个限速档位的下载

![课程服务端与参考服务端的逐轮吞吐量及配对比](../docs/figures/fig-17-2.png)

| 服务端 | 10 Mbit/s 中位数 | 20 Mbit/s 中位数 | 高低档配对比中位数 |
| --- | ---: | ---: | ---: |
| 课程 Python 服务端 | 9.5133 Mbit/s | 18.9163 Mbit/s | 1.9877 |
| Python 标准库参考服务端 | 9.5106 Mbit/s | 18.9390 Mbit/s | 1.9902 |

两个服务端各有 10 对，每次下载 8 MiB。每轮以实收正文和整次耗时计算有效吞吐，再将同一服务、同一轮的高低档相除。速率的中位数和配对比的中位数分别统计。[逐次测量](../network/evidence/shaping/measurements.jsonl) · [整形器参数](../network/evidence/shaping/shaper.json) · [标准库复算](../tools/summarize_rates.py)

报告中另有每档五次的单服务测量，所得中位数为 9.563065、19.119988 Mbit/s，该批数据未并入上表的双服务统计。公开仓库中的 40/80 Mbit/s 对照每种服务各一对，样本量另计，多档结果须按服务和轮次分别解释。[40/80 Mbit/s 记录](../network/evidence/custom-rates/measurements.jsonl)

## 实验 19　同一个应用序号的无线往返时间

![三种预热条件及两个随机运行的首包与后续包RTT](../docs/figures/fig-19-2.png)

CSV 每行依次记录 TX 或 RX、业务序号、仿真时钟（µs）和应用字节数。例如冷启动 run 1 的序号 0 在 2,000,000 µs 发出，2,006,756 µs 收到，应用 RTT 为 **6.756 ms**。图中右侧按同一轮序号 1–4 的 RTT 取中位数。[仿真源码](../experiments/wireless/wifi.cc)

| 仿真条件 | Run 1 | Run 2 |
| --- | --- | --- |
| 冷启动 | [6.756 ms，逐包回调](../experiments/evidence/wifi/cold/callbacks.csv) | [14.916 ms，逐包回调](../experiments/evidence/wifi/run2-cold/callbacks.csv) |
| UDP 预热 | [0.480 ms，逐包回调](../experiments/evidence/wifi/traffic-warm/callbacks.csv) | [0.480 ms，逐包回调](../experiments/evidence/wifi/run2-traffic-warm/callbacks.csv) |
| 仅预填 ARP | [2.920 ms，逐包回调](../experiments/evidence/wifi/arp-only/callbacks.csv) | [2.920 ms，逐包回调](../experiments/evidence/wifi/run2-arp-only/callbacks.csv) |

## 实验 19　首包时延分解与固定速率对照

![默认速率下，仅预填 ARP 与 UDP 预热的往返时间分解](../docs/figures/fig-19-4.png)

两端抓包记录了[首包的四个时刻](复核数据/19-首包四时刻.csv)。去程和回程各缩短 1,212 μs，服务端收发间隔缩短 16 μs，去程与回程合计占差值的 2,424 / 2,440 ≈ 99.34%。单凭抓包中的 MCS 变化无法判断原因，因此另做同速率对照。

| 速率策略 | 仅预填 ARP | 先交换 UDP | 10 对差值的中位数 |
| --- | ---: | ---: | ---: |
| 默认自适应 | 2.920 ms | 0.480 ms | +2,440 μs |
| 固定 HtMcs0 | 2.920 ms | 2.912 ms | +8 μs |
| 固定 HtMcs7 | 0.480 ms | 0.488 ms | −8 μs |

在本场景中，同一档内剩余的 8 μs 差异出现在应用发送到客户端发出首帧之间。十个运行编号下的结果一致。固定速率时也更换了速率管理器，结论限于当前配置。[仿真与复核方法](../experiments/wireless/rate_control/README.md) · [逐包时刻](../experiments/evidence/wifi-rate-control/packets.csv) · [汇总](../experiments/evidence/wifi-rate-control/summary.json)

## 重绘图表

上文图 17-2、图 19-2 和图 19-4 取自公开报告的第 36、41、43 页。原测统计图保留为[配对下载](图表/17-限速配对.png)、[无线 RTT](图表/19-无线RTT.png)和[首包分解](复核数据/19-首包RTT分解.png)。脚本重绘原测图，版式与报告中的 Word 图表不同，取值和分组可逐项复算。

在仓库根目录、装有中文字体的 Python 环境运行。命令读取随仓库保存的数据，不启动下载实验或无线仿真。

```sh
python -m pip install matplotlib
python tools/build_figures.py --output runtime/figures
```

上述命令输出两张 300 dpi PNG 和 `figure-data.json`。JSON 保留各组输入、计算口径及源文件摘要，适合对照绘图结果。不同系统使用的中文字体可能不同，核对数值时以原始样本和统计结果为准。[制图源码](../tools/build_figures.py) · [发布图表数据](图表/figure-data.json) · [返回首页](../README.md)

在仓库副本中运行 `python tools/make_report_evidence.py` 可重绘首包分解图并重建复核表。仅检查数据时用 `python tools/make_report_evidence.py --check`，无需安装绘图库。
