"""Public, independently written KNN teaching view using sklearn's bundled Iris dataset."""

import streamlit as st
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier

flower = load_iris()
train, test, labels, expected = train_test_split(
    flower.data, flower.target, test_size=0.2, random_state=42
)
st.title("用四个花部尺寸预测 Iris 类别")
neighbors = st.sidebar.slider("邻居数", min_value=1, max_value=15, value=3)
dimensions = []
for index, (label, initial) in enumerate(
    zip(("萼片长", "萼片宽", "花瓣长", "花瓣宽"), (5.0, 3.0, 1.5, 0.2))
):
    column = flower.data[:, index]
    dimensions.append(
        st.sidebar.slider(label, float(column.min()), float(column.max()), initial, 0.1)
    )
classifier = KNeighborsClassifier(n_neighbors=neighbors).fit(train, labels)
st.metric("留出集准确率", f"{classifier.score(test,expected):.2%}")
if st.sidebar.button("预测品种"):
    name = flower.target_names[classifier.predict([dimensions])[0]]
    st.success(f"**{name}**")
