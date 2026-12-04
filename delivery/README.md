# 图表与证据

本目录收录报告中的两张可重绘统计图。逐次输入与对应实验代码放在一起，可在 GitHub 直接打开。报告其余截图随正式提交文件保存。[19 项实验索引](../course/README.md)

## 实验 17　相同文件在两个限速档位的下载

![课程服务端与参考服务端的逐轮吞吐量及配对比](图表/17-限速配对.png)

| 服务端 | 10 Mbit/s 中位数 | 20 Mbit/s 中位数 | 高低档配对比中位数 |
| --- | ---: | ---: | ---: |
| 课程 Python 服务端 | 9.5133 Mbit/s | 18.9163 Mbit/s | 1.9877 |
| Python 标准库参考服务端 | 9.5106 Mbit/s | 18.9390 Mbit/s | 1.9902 |

两个服务端各有 10 对，每次下载 8 MiB。每轮以实收正文和整次耗时计算有效吞吐，再将同一服务、同一轮的高低档相除。速率的中位数和配对比的中位数分别统计。[逐次测量](../network/evidence/shaping/measurements.jsonl) · [整形器参数](../network/evidence/shaping/shaper.json) · [标准库复算](../tools/summarize_rates.py)

报告中另有每档五次的单服务测量，所得中位数为 9.563065、19.119988 Mbit/s，原始日志随完整课程包提供。公开仓库中的 40/80 Mbit/s 对照每种服务各一对，样本量另计，多档结果须按服务和轮次分别解释。[40/80 Mbit/s 记录](../network/evidence/custom-rates/measurements.jsonl)

## 实验 19　同一个应用序号的无线往返时间

![三种预热条件及两个随机运行的首包与后续包RTT](图表/19-无线RTT.png)

CSV 每行依次记录 TX 或 RX、业务序号、仿真时钟（µs）和应用字节数。例如冷启动 run 1 的序号 0 在 2,000,000 µs 发出，2,006,756 µs 收到，应用 RTT 为 **6.756 ms**。图中右侧按同一轮序号 1–4 的 RTT 取中位数。[仿真源码](../experiments/wireless/wifi.cc)

| 仿真条件 | Run 1 | Run 2 |
| --- | --- | --- |
| 冷启动 | [6.756 ms，逐包回调](../experiments/evidence/wifi/cold/callbacks.csv) | [14.916 ms，逐包回调](../experiments/evidence/wifi/run2-cold/callbacks.csv) |
| UDP 预热 | [0.480 ms，逐包回调](../experiments/evidence/wifi/traffic-warm/callbacks.csv) | [0.480 ms，逐包回调](../experiments/evidence/wifi/run2-traffic-warm/callbacks.csv) |
| 仅预填 ARP | [2.920 ms，逐包回调](../experiments/evidence/wifi/arp-only/callbacks.csv) | [2.920 ms，逐包回调](../experiments/evidence/wifi/run2-arp-only/callbacks.csv) |

## 重绘两张图

在仓库根目录、装有中文字体的 Python 环境运行。命令读取随仓库保存的数据，不启动下载实验或无线仿真。

```sh
python -m pip install matplotlib
python tools/build_figures.py --output runtime/figures
```

输出为两张 300 dpi PNG 和 `figure-data.json`。JSON 保留各组输入、计算口径及源文件摘要，适合对照绘图结果。不同系统使用的中文字体可能不同，核对数值时以原始样本和统计结果为准。[制图源码](../tools/build_figures.py) · [发布图表数据](图表/figure-data.json) · [返回首页](../README.md)
