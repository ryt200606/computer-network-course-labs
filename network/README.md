# 协议复核与可重复的隔离拓扑

对照报告阅读时，从[逐题索引](../course/README.md)找到协议，再进[字段解析](packets.py)、[历史记录判定](review.py)或[分片和 ACK 教学分析](teaching.py)。需要查看采集流程时，读[隔离网络执行器](live.py)。现成的[逐次下载记录](evidence/shaping/measurements.jsonl)可直接复算。

`python tools/summarize_rates.py` 从默认的 `network/evidence/shaping/measurements.jsonl` 读取 40 次实测，按服务器实现、带宽档位与轮次配对，重算成功率、中位有效吞吐和高低速比。输入记录中有状态码、预期与实际字节数、首部到达时间、首包时间、总时长和正文 SHA-256。标准库可以完成这项复核。

## 运行隔离实验

```sh
python -m network.live dns runtime/dns-demo
python -m network.live netpath runtime/path-demo
python -m network.live shaping runtime/shaping-demo '{"pairs":2,"low_mbps":8,"high_mbps":18}'
```

现场运行使用 Linux 网络命名空间和 veth 构建临时拓扑，需在授权的专用 Linux 机或 Windows 的 Ubuntu-24.04 WSL 环境准备 iproute2、ethtool、tcpdump、tshark。DNS 专题还需 dnsmasq、dig。完整场景还需要 DHCP 客户端、ping 和 JDK 17 等，执行器在启动时检测对应工具和权限。每次写入独立输出目录，正常结束和受控取消都会记录资源清理结果。

`network/packets.py` 从原始字节解析链路层、IPv4 和传输层字段，`network/review.py` 可以复核教师单独提供的兼容课程证据。公开教学构造样例和本项目现场测量在结果中分别标明来源。仓库内的诊断仅使用程序创建的隔离节点。可运行 `python -m unittest network.test_review` 验证解析及场景参数边界。
