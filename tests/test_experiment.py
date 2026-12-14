"""Small hand-checkable examples and full offline reproducibility tests."""
from itertools import combinations
import json

import numpy as np
import pandas as pd
import pytest

import experiment as exp


def test_topology_and_inverted_edges():
    # Inputs 0,1 feed 2. Gate 3 takes signals from 0 and 2. Outputs 4,5.
    g = dict(node_type=[0, 0, 2, 2, 1, 1],
             edge_index=[[4, 2, 5, 2, 3, 3], [3, 1, 2, 0, 0, 2]],
             edge_type=[0, 1, 0, 1, 0, 0])
    f, cone = exp.describe(g)
    assert f["depth"] == 3 and cone[:4] == [3, 2, 2, 1]
    assert f["relative_depth"] == f["branch_share"] == .5
    assert f["double_inversion"] == .5 and f["inversion_share"] == 1/3
    g["edge_index"][1][0] = 4
    with pytest.raises(ValueError, match="topological"):
        exp.describe(g)


def test_greedy_rewards_complementarity_and_breaks_ties():
    scores = np.array([[.1, .1, .55, .55], [.4, .45, .01, .01]])
    w = np.array([.5, .5])
    assert exp.select(scores, w, False, 2).tolist() == [0, 1]
    assert exp.select(scores, w, True, 2).tolist() == [0, 2]
    assert exp.select(np.ones((2, 4)), w, True, 4).tolist() == [0, 1, 2, 3]


def test_exact_random_curve_with_ties():
    y = np.array([13, 10, 10, 14, 28])
    brute = [np.mean([min(sub) for sub in combinations(y, b)]) for b in range(1, 6)]
    np.testing.assert_allclose(exp.random_curve(y, len(y)), brute)


def test_weights_ignore_query_scale_for_constant_column():
    train = pd.DataFrame({"x": [1, 3], "z": [5, 5]})
    w = exp.weights(train, train.iloc[0], ["x", "z"])
    np.testing.assert_allclose(w, [.75, .25])


def test_full_run_and_independent_csv_check(tmp_path):
    exp.run(tmp_path)
    for name in ("summary.csv", "features.csv", "weights.csv", "trials.csv", "pairing.json"):
        a = (tmp_path / name).read_text()
        b = (exp.ROOT / "docs/study" / name).read_text()
        if name.endswith(".csv"):
            pd.testing.assert_frame_equal(pd.read_csv(tmp_path/name),
                                          pd.read_csv(exp.ROOT/"docs/study"/name),
                                          check_exact=False, rtol=1e-10, atol=1e-10)
        else:
            assert [i["as_good"] for i in json.loads(a)] == [i["as_good"] for i in json.loads(b)]
    df = pd.read_csv(tmp_path / "trials.csv")
    assert len(df) == 13 * 7 * 20
    for role in ("val", "test"):
        raw = pd.read_csv(exp.OPENABC_DIR / f"splits/set2/{role}.csv")
        for (name, method), trials in df[df.split == role].groupby(["design", "method"]):
            counts = raw[raw.design == name].set_index("syn_id").and_count
            assert (trials.optimum == counts.min()).all()
            assert trials.best.is_monotonic_decreasing
            assert (trials.gap_pct >= 0).all()
            if method == "random":
                assert trials.best.iloc[0] == pytest.approx(counts.mean())
                continue
            assert trials.syn_id.nunique() == 20
            y = counts.loc[trials.syn_id.astype(int)]
            np.testing.assert_array_equal(y, trials.and_count)
            np.testing.assert_array_equal(y.cummin(), trials.best)
            np.testing.assert_allclose(100 * (y.cummin()/counts.min() - 1),
                                       trials.gap_pct, atol=1e-10)


def test_no_query_outcomes_used_for_selection(monkeypatch, tmp_path):
    original = exp.load
    def changed(role):
        y = original(role)
        return y if role == "train" else y.iloc[:, ::-1].set_axis(y.columns, axis=1)
    monkeypatch.setattr(exp, "load", changed)
    exp.run(tmp_path)
    original_trials = pd.read_csv(exp.ROOT / "docs/study/trials.csv")
    perturbed = pd.read_csv(tmp_path / "trials.csv")
    assert original_trials.syn_id.equals(perturbed.syn_id)
    assert not original_trials.and_count.equals(perturbed.and_count)


def test_live_recommendation_never_loads_holdouts(monkeypatch):
    original = exp.load

    def train_only(role):
        assert role == "train"
        return original(role)

    monkeypatch.setattr(exp, "load", train_only)
    rec = exp.recommend("aes_xcrypt", "cover", 8)
    assert len(rec["shortlist"]) == 8
    assert rec["shortlist"][-1]["syn_id"] == 1276
    assert sum(rec["weights"].values()) == pytest.approx(1)
    assert len(rec["shortlist"][-1]["operations"]) == 20
