# 计算机网络课程实验

《计算机网络实验报告》配套源码与实验记录。题号与报告目录一致：01–04 路由与交换，05–14 Wireshark 协议分析，15–18 网络开发，19 为 ns-3 无线仿真选做。

| 老师想做什么 | 从哪里开始 |
| --- | --- |
| 按报告题号查源码、核对某道题 | [19 项实验索引](course/README.md) — 每题列出可看的输入、实现和判定依据 |
| 用自己的电脑跑一次实验 | [实操与复现](docs/复现实验.md) — 从公开回放、回环实测到可选的隔离网络环境 |
| 看懂网页、执行器和证据文件如何配合 | [源码导读](docs/README.md) — 从一次学生运行追到教师评阅 |
| 核对报告中的下载速率或无线首包时延 | [图表与证据](delivery/README.md) — 图、逐次记录、计算方法并排索引 |

## 先复算实验 17

装有 Python 3.11 或更高版本即可。以下命令读取仓库自带的 40 条下载记录，只用标准库。在使用 `python3` 命令的系统上，将 `python` 换为 `python3`。

```sh
git clone https://github.com/ryt200606/computer-network-course-labs.git
cd computer-network-course-labs
python tools/summarize_rates.py
```

每次下载同一份 8 MiB 文件。课程服务端在 10、20 Mbit/s 两档各有 10 次完整响应，有效吞吐中位数分别为 **9.5133、18.9163 Mbit/s**。同一轮先算高低档比值，再取 10 对的中位数，得到 **1.9877**。脚本也会输出参考服务端的结果和正文 SHA-256。[逐次测量记录](network/evidence/shaping/measurements.jsonl) · [复算源码](tools/summarize_rates.py)

要检查全课程的公开数据，在同一目录运行 `python -m course.check`。输出按 01–19 列出数据来源和判定。要生成一次新的测量，可从实验 15 的本机 Web 服务开始。[实操步骤](docs/复现实验.md#web)

## 打开浏览器工作台

Windows 安装 64 位 Python 3.13（含 `py` 启动器）和 Node.js 22.12 或更高兼容版本（含 npm），在仓库根目录双击 **启动课程工作台.cmd**。首次会安装依赖、构建前端并打开本机页面，需要联网。默认地址为 `http://127.0.0.1:8765`。可以从实验 07 的 IPv4 分片入手，选中一片，查看缺失时对应的字节区间。结束时在启动窗口按 Ctrl+C。[Windows 启动入口](启动课程工作台.cmd) · [Linux 与 WSL 操作步骤](docs/复现实验.md#workbench)

## 仓库目录

| 目录 | 内容 |
| --- | --- |
| [course/](course/README.md) | 题目、公开练习输入、逐题回放与断言 |
| [network/](network/README.md) | 帧与协议解析、Cisco 记录复核、Linux 隔离拓扑、逐次下载记录 |
| [experiments/](experiments/README.md) | Python Web、Java、邮件、Streamlit、ns-3 实现与各自的观测文件 |
| [frontend/](frontend/README.md) · [backend/](backend/README.md) | 学生工作台、教师评阅页面、运行 API、任务队列及证据存取 |
| [delivery/](delivery/README.md) · [tools/](tools/) | 报告插图、图表数据，以及启动、复算和制图脚本 |
| [docs/](docs/README.md) | 源码导读与本机实操指南 |

公开回放中，01–13 使用教学构造样例，14–18 读取项目实测的公开字段，19 读取 ns-3 的应用回调。正式报告随课程单独提交，教师持有的完整离线包另含历史原件。核对具体题目时，索引会标明哪一类材料支持该结论。[逐题证据范围](course/README.md)
