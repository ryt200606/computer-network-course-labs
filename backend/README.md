# 工作台服务

从一次学生运行开始，可依次阅读[运行 API](main.py)、[执行队列](worker.py)、[运行与证据存储](store.py)。班级、提交和评阅在[教学接口](teaching.py)。第一次启动整个网站，请按[本机实操指南](../docs/复现实验.md#workbench)同时准备前端。

从仓库根目录执行命令。Python 3.11+ 运行 FastAPI 和课程执行器。命令行复核 19 项公开样例仅用标准库。

```sh
python -m course.check
python -m pip install -r backend/requirements.txt python-docx
python -m backend.cli serve --host 127.0.0.1 --port 8765
```

前端构建一次后由同一个服务提供。进入 `frontend` 运行 `npm ci`、`npm run build`，然后重启服务并访问 `http://127.0.0.1:8765`。API 文档位于 `/docs`。私人的 SQLite 数据、证据文件和执行目录默认写在 `runtime/`。Word 使用 python-docx，PDF 需本机 Edge 或 Chromium。

## 学生运行与教师复评

学生先写预测，再创建回放或现场任务。每轮保存实验版本和参数。用事件列表跟踪执行，可带上上一条事件的 ID，通过 `?after=...` 只读后续事件。完成后可查看断言、下载证据并复验 SHA-256。教师发布题目后，学生提交本人的运行、答案和证据引用。公开摘要和私有提交包由两个不同入口导出，后者含学生文字及教师意见，教师导入后可独立复评。

个人模式使用回环地址。班级模式配置 `NETLAB_MODE=class`、`NETLAB_HOME`、`NETLAB_DATABASE_URL`，可用 PostgreSQL 或 SQLite。先运行 `python -m backend.cli init`，再用 `python -m backend.cli user teacher --role teacher` 设置初始账号。班级部署应将用户目录放在受保护的持久卷，使用 HTTPS 反向代理，并设置 `NETLAB_HTTPS=1`。班级未启用隔离拓扑时，相关任务会记录为 blocked。

## 独立执行、备份和验收

API 设置 `NETLAB_WORKER=0` 可独立部署，另行运行 `python -m backend.cli worker`。为需要特权的 DNS、网络路径、整形实验准备专门的执行机，API 配置 `NETLAB_TOPOLOGY_ENABLED=1`，该执行器设置 `NETLAB_EXECUTOR=topology`。普通班级执行器使用 `general`。各机须读取同一持久证据卷。

```sh
python -m backend.cli backup classroom-private.zip
python -m backend.cli restore classroom-private.zip
```

还原时使用空数据库和新证据目录。备份保存账户口令哈希、班级、成绩与原始证据，只交给经授权的教学管理员。测试可用 `pip install -r backend/tests/requirements.txt`，随后运行 `python -m backend.tests.verify`、`python -m backend.tests.event_cursor` 与 `python -m backend.tests.parameters`。默认使用临时 SQLite，独立 PostgreSQL 验收可设置 `NETLAB_TEST_DATABASE_URL` 指向空库。
