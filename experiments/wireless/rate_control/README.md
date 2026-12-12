# 实验 19 补测 · 预热后的首包为什么更快

预填两端的 ARP 缓存后，正式 Echo 仍比提前交换一次 UDP 慢。若差距主要来自首包的数据速率选择，把两组的数据帧固定在同一档时，这个差距应该明显缩小。这里用两个固定档分别检验这一预测。

## 先看首包

以同一个随机运行编号下「仅预填 ARP」减去「先交换 UDP」计算差值。每个条件的首包取序号 0，按客户端应用回调相减。下表单位为微秒，括号内为请求和应答的 Radiotap MCS 索引。

| 速率策略 | 仅预填 ARP | 先交换 UDP | 10 对差值的中位数 | 差值最小至最大 |
| --- | ---: | ---: | ---: | ---: |
| 默认 IdealWifiManager | 2920（0、0） | 480（7、7） | +2440 | +2440 至 +2440 |
| 固定 HtMcs0 | 2920（0、0） | 2912（0、0） | +8 | +8 至 +8 |
| 固定 HtMcs7 | 480（7、7） | 488（7、7） | −8 | −8 至 −8 |

用 [逐包记录](../../evidence/wifi-rate-control/packets.csv) 的客户端和服务端时刻定位这 2440 μs。以下时间都从应用发出正式首包的 2.000000 s 起算。

| 默认速率下的预热方式 | 客户端发请求 | 服务端收请求 | 服务端发应答 | 客户端收应答 |
| --- | ---: | ---: | ---: | ---: |
| 仅预填 ARP | 10 | 1400 | 1530 | 2920 |
| 先交换 UDP | 10 | 188 | 302 | 480 |

默认档的去程与回程观测区间各从 1390 降至 178 μs，服务端收发间隔从 130 降至 114 μs。三段缩短的时间合计为 1212 + 16 + 1212 = 2440 μs。两个固定档内，这三段的长短都不随预热方式变化。剩余的 +8 和 −8 μs 恰好落在应用发出请求至首帧出现之间，对应 10 与 2 μs、10 与 18 μs。

在这套仿真配置中，数据帧速率选择能解释预热带来的大部分首包差距。固定档同时更换了速率管理器，不能从这组数据单独估计所有 MAC 机制的贡献。10 个随机运行编号的首包读数逐组相同，只能说明本场景结果可复现。结论限于此拓扑、负载与仿真参数。

## 如何复算

以下命令从工程根目录执行。第一条只需 Python 3 标准库，可在 Windows 或 Linux 上运行，不会改写证据。

```sh
python -B experiments/wireless/rate_control/verify.py
```

脚本复核 60 组回调及 180 个抓包，逐一匹配 300 对 Echo 的方向、序号、字节数、各端时刻、MCS 和预热帧。每个场景在 `experiments/evidence/wifi-rate-control/run-NN/速率/预热方式/` 下保存 `callbacks.csv` 与节点 0、1、2 的三个 pcap。回调列依次为 TX 或 RX、业务序号、仿真微秒数、载荷字节数。汇总及逐包数据每次都从原始文件重算，并与 [汇总](../../evidence/wifi-rate-control/summary.json)、逐包记录和 [SHA-256 校验表](../../evidence/wifi-rate-control/SHA256SUMS.txt) 比较。

复算程序的解析器只适用于本场景的 ns-3.41 Radiotap 和 QoS 数据帧格式。可用 TShark 独立查看第 1 轮默认档的首包，预填 ARP 对应第 1、3 帧，UDP 预热对应第 11、13 帧。

```sh
for mode in arp-only traffic-warm; do
  tshark -n -r "experiments/evidence/wifi-rate-control/run-01/default/$mode/wifi-0-0.pcap" \
    -Y 'udp.port==9' -T fields -e frame.number -e frame.time_epoch -e udp.length -e radiotap.mcs.index
done
```

## 如何重新仿真

实测环境为 WSL2 Ubuntu 24.04、g++ 13.3.0、ns-3.41。沿用原实验的 `NETLAB_NS3_PREFIX` 缓存，默认路径为 `$HOME/.cache/netlab-course/ns3/root/usr`。也可由 pkg-config 提供 ns-3.41 的开发库。新输出目录必须尚不存在。

```sh
timeout 240 python3 -B experiments/wireless/rate_control/run.py runtime/wifi-rate-repeat
python3 -B experiments/wireless/rate_control/verify.py runtime/wifi-rate-repeat
```

[运行脚本](run.py) 校验 [原场景](../wifi.cc) 的源码摘要，在临时目录生成 C++ 文件，只增加速率管理器选择和名称记录。默认配置保留原管理器，两个固定组使用 ConstantRateWifiManager 的 DataMode 参数。编译与每次仿真分别设有超时。

实验固定 seed=1，每个 run 1–10 均做三档速率和两种预热方式的完整配对。三节点位置为 0、10、20 m，802.11n Ad-hoc，节点 0 向节点 1 发送 Echo，节点 2 旁观。预填组在两端设置 ARP 缓存，流量预热组在 0.5 s 向端口 9001 发送 64 B Echo。正式流在 2–6 s 每秒向端口 9 发送 1024 B，前四字节携带序号 0–4，8 s 停止。本补测不合并另一次 ns-3.48 的 15 s 结果。
