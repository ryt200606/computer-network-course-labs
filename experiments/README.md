# 应用实验与无线仿真

| 报告题号 | 实现 | 可直接查看的观测 |
| --- | --- | --- |
| 14　邮件收发 | [邮件实验](mail_lab.py) | [多封邮件的数量、字节及 UID 核对](evidence/mail/public-summary.json) |
| 15　Web 服务器 | [Python 服务端](web_server.py) | [Windows 排队计时](evidence/web/queue.json) · [Linux 排队计时](evidence/web-linux/queue.json) |
| 16　UDP 组播 | [Java 组播程序](java/MulticastLab.java) · [按序号收发](java/SequencePeer.java) | [组内、异组与序号](evidence/multicast/public-sequence.json) |
| 17　HTTP 测量 | [Java 测量客户端](java/HttpMeasure.java) | [超时后恢复的三次请求](evidence/http-delay/mixed.jsonl) |
| 18　Streamlit | [公开 Iris 页面](iris_course.py) · [网络结果交互页面](compare_network.py) | [双会话读数](evidence/iris/browser/public-checks.json) |
| 19　无线仿真 | [两节点广播](wireless/course-simple-adhoc.cc) · [三节点 Echo](wireless/wifi.cc) | [预热条件及六组逐包回调](../delivery/README.md) |

首次上手可从[本机 Python Web 实测](../docs/复现实验.md#web)开始；各场景的命令分派在[实验入口](live.py)。

从仓库根目录启动预定义场景，最后一个参数是 JSON 对象，输出使用新的空目录。PowerShell 的旧版本可省略 JSON 使用默认值，或通过工作台填写参数。

```sh
python -m experiments.live http runtime/http-demo '{"payload_bytes":4096,"header_delay_ms":180}'
python -m experiments.live web runtime/web-demo '{"workers":4}'
python -m experiments.live multicast runtime/multicast-demo '{"count":8}'
python -m experiments.live mail runtime/mail-demo '{"count":3}'
```

HTTP 与组播使用 JDK 17 的 java 和 javac。HTTP 在回环上测完整、未知长度、正文截断及超时恢复，公开读数位于 `experiments/evidence/http-delay/`。组播样例记录本机的序号、重复到达与异组过滤。邮件场景需要 aiosmtpd，其余可选应用依赖见 `requirements-apps.txt`。生成的邮件投递和 POP3 下载均在临时回环服务内完成。

## 两个独立的应用会话

安装 `requirements-apps.txt` 后运行 `python -m experiments.live iris runtime/iris-demo '{"k":5}'`。公开版附带独立编写的 Iris 页面，使用 scikit-learn 的示例数据。这条命令用 Streamlit AppTest 建立两个会话，分别修改控件，并核对参考分类和准确率。要在真实浏览器中检查会话隔离并保存截图，可按[双浏览器操作步骤](../docs/复现实验.md#iris-browsers)运行[浏览器检查脚本](browser_iris.mjs)。历史的浏览器控件数值与分类摘要见 `experiments/evidence/iris/browser/public-checks.json`，该摘要来源于此前教师版本的两会话实验。

持有相同课程归档的教师可运行 `python tools/restore_private_iris.py 教师归档.zip`，脚本只将匹配既定 SHA-256 的页面保存到本地 `runtime/instructor-iris.py`。设置 `NETLAB_IRIS_APP` 为这个文件的绝对路径即可让 AppTest 选择教师页面。

## 仿真与字段

`python -m experiments.live wifi runtime/wifi-demo '{"count":5}'` 在 Linux 或 WSL 使用 ns-3、g++ 和 TShark，按相同序号匹配应用层发送与接收。公开的 `evidence/wifi/cold/callbacks.csv` 和 `evidence/wifi/arp-only/callbacks.csv` 可在无仿真工具时比较冷启动与地址解析预热。每行依次为事件、序号、模拟时钟微秒和应用字节数。ns-3 示例源码 `wireless/course-simple-adhoc.cc` 的版权与 GPL-2.0-only 标记保留在文件头，许可证全文见同目录 `COPYING.GPL-2`。
