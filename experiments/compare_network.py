"""Streamlit worksheet comparing archived Windows and Linux Web experiments."""
import json
from pathlib import Path
import streamlit as st

root = Path(__file__).resolve().parent/"evidence"
available = {"Windows":"web","Linux":"web-linux"}
st.title("Web 排队对照")
st.caption("两次本机回环实测均有一个请求延迟补齐首部。选择同一指标比较两次运行。")
left = st.selectbox("左侧运行", list(available),index=0)
right = st.selectbox("右侧运行", list(available),index=1)
choice = st.radio("观测指标",["串行第二请求","并发第二请求"])
def load(name):
    path = root/available[name]/"result.json"
    row = json.loads(path.read_text(encoding="utf-8"))
    return next(m["value"] for m in row["metrics"] if m["label"]==choice)
a,b = load(left),load(right)
st.metric("左侧耗时",f"{a:.3f} ms")
st.metric("右侧耗时",f"{b:.3f} ms")
st.metric("右侧减左侧",f"{b-a:+.3f} ms")
with st.expander("此次运行的原始计时"):
    for name in dict.fromkeys([left,right]):
        st.write(name)
        st.json(json.loads((root/available[name]/"queue.json").read_text(encoding="utf-8")))
