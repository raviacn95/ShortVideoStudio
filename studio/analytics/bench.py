from __future__ import annotations

from typing import Any

_MODELS = ["LinearRegression", "Ridge", "DecisionTreeRegressor"]


def pick(items: list[dict[str, Any]]) -> str | None:
    try:
        import pandas as pd
        from sklearn.model_selection import train_test_split
    except ImportError:
        return "LinearRegression"

    frame = pd.DataFrame(
        {
            "duration": [float(item.get("duration") or 0) for item in items],
            "hook_words": [len(str(item.get("hook_text") or "").split()) for item in items],
            "topic": [str(item.get("topic") or "") for item in items],
            "hook_variant": [str(item.get("hook_variant") or "") for item in items],
            "score": [float(item["score"]) for item in items],
        }
    )
    if frame["score"].nunique() < 2 or len(frame) < 8:
        return None
    train, test = train_test_split(frame, test_size=0.25, random_state=42)
    features = ["duration", "hook_words", "topic", "hook_variant"]
    try:
        from lazypredict.Supervised import LazyRegressor

        reg = LazyRegressor(
            verbose=0,
            ignore_warnings=True,
            regressors=_MODELS,
            predictions=False,
            random_state=42,
            n_jobs=1,
        )
        models, _ = reg.fit(train[features], test[features], train["score"], test["score"])
        if models is None or len(models) == 0:
            return None
        return str(models.index[0])
    except ImportError:
        from sklearn.linear_model import LinearRegression

        reg = LinearRegression()
        num = ["duration", "hook_words"]
        reg.fit(train[num], train["score"])
        return reg.__class__.__name__
