# 源码导读

[实验报告 PDF](report.pdf) · [在线正文](report.md) · [实验记录](../delivery/README.md) · [离线核验程序](../tools/verify.py)

如果手边已有实验编号，直接查[19 项实验索引](../course/README.md)。如果要在本机运行，打开[实操指南](复现实验.md)。本页回答的是一条结果怎样从输入走到工作台页面。

## 从报告中的一个数字找到计算代码

以实验 17 的 **9.5133 Mbit/s** 为例，从结果向下读只需三步。

1. 打开 `measurements.jsonl`，找 `server="course"`、`rate_mbps=10` 的 10 行。每行是一项请求，`pair` 标出同一服务的配对轮次。[40 条逐次记录](../network/evidence/shaping/measurements.jsonl)
2. 看 `summarize`。它只给完整成功的请求计有效吞吐，每行计算 `read_body_bytes × 8 ÷ (total_ms × 1000)`，再对同一服务、同一档位取中位数。若要跟踪这几个字段何时产生，再看 Java 客户端读响应头、循环读正文和记录终态的代码。[复算函数](../tools/summarize_rates.py) · [Java 客户端](../experiments/java/HttpMeasure.java)
3. 网页首页的吞吐卡片直接使用这份公开 JSONL，选择一个档位可展开该档的原始轮次。报告插图还画出参考服务端及配对比。[首页图表组件](../frontend/src/ArchiveRates.tsx) · [图表与证据](../delivery/README.md)

## 跟踪一次学生运行

以实验 07 的公开分片练习为例。回放直接读取已知输入，适合在本机核对；选择现场场景时，执行器才会启动相应的实验程序。

| 顺序 | 在代码中找什么 | 入口 |
| --- | --- | --- |
| 1. 选题 | `labs()` 将报告编号对应到公开题目、作答要求与评分要点。 | [课程目录](../course/catalog.py) · [题目定义](../course/labs.json) |
| 2. 发起运行 | 工作台 `start()` 提交题号、模式、预测和幂等键。API 检查该题允许的场景和参数，返回运行编号。 | [工作台](../frontend/src/Workbench.tsx) · [运行接口](../backend/main.py) |
| 3. 计算结果 | `execute()` 领取运行任务。公开回放读取题目样例；实验 07 会生成分片范围和缺口分析。现场运行按场景分派到应用或网络模块。 | [任务执行器](../backend/worker.py) · [公开回放](../course/replay.py) · [报文教学分析](../network/teaching.py) |
| 4. 查看证据 | 网页按运行编号续读事件、请求结果及文件列表。分片页面可选中要忽略的一片，重新计算缺失区间。 | [报文交互](../frontend/src/PacketAnalysis.tsx) · [区间计算](../frontend/src/packetRanges.ts) |
| 5. 提交与评阅 | 学生提交本人的运行及作答，教师查看引用的证据、写评语和成绩。个人模式默认用 SQLite；运行目录、数据库和按摘要保存的文件由后端管理。 | [课堂页面](../frontend/src/Classroom.tsx) · [作业与评阅接口](../backend/teaching.py) · [数据存储](../backend/store.py) |

只关心实验算法时，直接读应用和协议模块即可。Web 服务端如何处理两个连接，见 [Python 服务端](../experiments/web_server.py)；TCP、IPv4、ARP 等字段怎样从二进制报文解析，见[报文解析](../network/packets.py)；无线请求与回包怎样按业务序号配对，见[仿真源码](../experiments/wireless/wifi.cc)和[无线字段处理](../experiments/wireless/fields.py)。

[返回仓库首页](../README.md)
