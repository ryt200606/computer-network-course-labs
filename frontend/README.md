# 浏览器工作台

前端用 React 与 TypeScript 实现。构建后的静态资源由 FastAPI 提供，网页与 API 使用同一个本地地址。首次启动的环境要求与命令见[实操指南](../docs/复现实验.md#workbench)。

| 页面上的操作 | 阅读的源码 |
| --- | --- |
| 从首页按报告编号选题，查看个人或班级入口 | [页面入口与课程目录](src/main.tsx) |
| 点击下载速率，展开十次测量的正文长度和耗时 | [首页吞吐量组件](src/ArchiveRates.tsx) · [输入 JSONL](../network/evidence/shaping/measurements.jsonl) |
| 写预测、选场景、看运行事件、打开证据 | [实验工作台](src/Workbench.tsx) · [运行接口](../backend/main.py) |
| 对实验 07 选片看缺口，对实验 09 选 ACK 看累计确认 | [报文分析视图](src/PacketAnalysis.tsx) · [区间计算](src/packetRanges.ts) |
| 教师发作业、学生提交、查看评语和成绩 | [课堂页面](src/Classroom.tsx) · [教学接口](../backend/teaching.py) |

修改前端后，在仓库根目录运行 `npm --prefix frontend run build`，刷新浏览器即可看到改动。首次手动构建须先执行 `npm --prefix frontend ci`。对分片和 ACK 的区间算法，可运行 `node frontend/tests/packet_ranges.mjs`。[构建脚本](build.mjs) · [区间测试](tests/packet_ranges.mjs) · [返回首页](../README.md)
