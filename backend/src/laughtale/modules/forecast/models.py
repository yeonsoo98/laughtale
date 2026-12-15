"""모델 등록. 분류기(상승 확률)만. 새 모델: MODELS 에 이름 → 만드는 함수."""

from collections.abc import Callable

from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

MODELS: dict[str, tuple[str, Callable[[], object]]] = {
    "logistic": ("로지스틱 회귀", lambda: make_pipeline(StandardScaler(), LogisticRegression(alpha=2.0, max_iter=2000))),
    "gbm": ("그래디언트 부스팅", lambda: HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.05, max_iter=150, l2_regularization=1.0, min_samples_leaf=50, random_state=0)),
    "forest": ("랜덤 포레스트", lambda: RandomForestClassifier(
        n_estimators=200, max_depth=4, min_samples_leaf=50, random_state=0, n_jobs=1)),
}


def make(name: str):
    if name not in MODELS:
        raise ValueError(f"모델: {', '.join(MODELS)}")
    return MODELS[name][1]()


def label(name: str) -> str:
    return MODELS[name][0]
