"""Versioned lessons with a public worksheet and an optional private archive workflow."""
import json
import os
from pathlib import Path

FOLDER=Path(__file__).resolve().parent
PUBLIC_TASKS=(
    "按顺序识别 Console 认证、用户模式、特权认证和特权模式。",
    "依据两条源地址学习记录，写出目的 MAC 对应的转发端口。",
    "对同一个目的地址比较默认、/24 和 /25 路由，解释下一跳选择。",
    "分别判断传输内容一致、重启后可用这两项结论所需的证据。",
    "在三条教学帧中应用协议显示过滤器，给出匹配帧号。",
    "将 ARP 请求与应答的协议地址对应，找出返回的链路地址。",
    "用八字节偏移和 MF 标志核清三个分片的边界及重组长度。",
    "排列 DHCP 四步，根据 ICMP 请求和应答序号计算回应率。",
    "用两端的初始序号检查三次握手中的两个确认号。",
    "比较相同应用载荷下 UDP 和 TCP 首部开销。",
    "按分段接收的正文重算总字节数，与 HTTP 长度字段比较。",
    "从返回码和回答数区分解析成功、NXDOMAIN 与超时。",
    "将 FTP 控制回复与数据连接字节数对应，论证下载完整性。",
    "根据投递数量、每封字节数和 UID 复核多封邮件的回环交付。",
    "比较串行与并发两轮的第二请求，解释排队带来的观测差异。",
    "比较同组、异组及发送序号，分别计算覆盖与重复数。",
    "按服务端和带宽分组重算中位有效吞吐，再解释同轮配对差异。",
    "对比两个独立浏览器的 Iris 控件状态，核查操作是否跨会话传播。",
    "按数据中的同一序号配对 TX、RX，计算首包应用往返时间。",
)

def labs():
    lessons=json.loads((FOLDER/"labs.json").read_text(encoding="utf8"))
    if os.environ.get("NETLAB_ARCHIVE"):return lessons
    for lab,task in zip(lessons,PUBLIC_TASKS):
        lab["version"]="public-1.0"
        lab["objective"]=task
        lab["question"]=task
        lab["steps"]=["写下预测，然后执行公开数据复核。",task,"打开本轮 public-input.json 或原始测量行，标出支持解释的输入字段。"]
        lab["rubric"]=["列明观测字段或样本行。","根据输入独立复算并解释结果。","说明教学构造、受控实测或仿真所限定的结论范围。"]
        lab["evidence"]=["公开样例及执行器输出"]
    return lessons

def lesson(key):
    return next(lab for lab in labs() if lab["id"]==key)
