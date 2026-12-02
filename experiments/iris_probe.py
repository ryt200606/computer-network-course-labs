"""Exercise two independent Streamlit sessions against the selected local teaching page."""
import hashlib
import os
import json
import sys
from importlib.metadata import version
from pathlib import Path
from streamlit.testing.v1 import AppTest
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier

app = Path(os.environ.get("NETLAB_IRIS_APP",Path(__file__).with_name("iris_course.py")))
requested_k = int(sys.argv[1])
sessions = [AppTest.from_file(str(app), default_timeout=40).run() for _ in range(2)]
iris = load_iris()
train, test, labels, test_labels = train_test_split(iris.data, iris.target, test_size=.2, random_state=42)
features = [(5.0, 3.0, 1.5, .2), (6.5, 3.0, 5.8, 2.2)]
rows = []
for session, values in zip(sessions, features):
    for slider, v in zip(list(session.sidebar.slider)[1:], values):
        slider.set_value(v)
    session.run()
for k in dict.fromkeys([1, 3, 15, requested_k]):
    for index, session in enumerate(sessions):
        selected = k if index == 0 else 16 - k
        session.sidebar.slider[0].set_value(selected).run()
        session.sidebar.button[0].click().run()
        values = tuple(s.value for s in list(session.sidebar.slider)[1:])
        reference = KNeighborsClassifier(n_neighbors=selected).fit(train, labels)
        expected = str(iris.target_names[reference.predict([values])[0]])
        accuracy = reference.score(test, test_labels)
        passed = (not session.exception and values == features[index] and expected in session.success[0].value
                  and session.metric[0].value == f"{accuracy:.2%}")
        rows.append(dict(session=index+1, k=selected, features=values, expected=expected,
                         observed=session.success[0].value, accuracy=accuracy, passed=passed))
from comparison_probe import examine
comparisons = examine()
print(json.dumps(dict(app_sha256=hashlib.sha256(app.read_bytes()).hexdigest(), rows=rows, comparisons=comparisons,
                      versions={p:version(p) for p in ("streamlit","pandas","scikit-learn","numpy")}),
                 ensure_ascii=True))
