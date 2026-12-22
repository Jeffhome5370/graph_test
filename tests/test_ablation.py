import json

import numpy as np
import pandas as pd
import pytest

import ablation as abl

OUT = abl.exp.ROOT / "docs/ablation"


@pytest.fixture(scope="module")
def study():
    tables = {role: abl.exp.load(role) for role in ("train", "val", "test")}
    features = pd.DataFrame.from_dict(
        {n: abl.exp.describe(g)[0] for n, g in abl.exp.load_design_graphs().items()}, orient="index")
    near = abl.seq.neighbors(np.asarray(abl.exp.load_recipe_table()))
    return tables, features, near, abl.ablation(tables, features, near)


def test_fake_neighbors():
    near = np.array([[1, 2], [0, 2], [0, 1], [0, 1]])
    fake = abl.relabel(near, np.random.default_rng(0))
    degrees = [sorted(np.bincount(g.ravel(), minlength=4)) for g in (near, fake)]
    assert degrees[0] == degrees[1] == [0, 2, 3, 3]
    drawn = abl.random_neighbors(50, 20, np.random.default_rng(0))
    for graph in (fake, drawn):
        for i, row in enumerate(graph):
            assert i not in row and len(set(row)) == len(row)


def test_matches_earlier_studies(study):
    *_, frame = study
    old = pd.read_csv(abl.exp.ROOT / "docs/study/trials.csv")
    new = pd.read_csv(abl.exp.ROOT / "docs/sequence/trials.csv")
    key = ["split", "design", "method", "budget"]
    for ref, methods, count in ((old, ["plain_cover", "random"], 13*2*10),
                                (new, list(abl.seq.METHODS), 27*5*10)):
        ref = ref[ref.method.isin(methods) & (ref.budget <= 10)]
        both = frame.merge(ref, on=key, suffixes=("", "_ref"))
        assert len(both) == len(ref) == count
        np.testing.assert_allclose(both.gap_pct, both.gap_pct_ref, atol=1e-10)
        ids = both[both.method != "random"]
        assert (ids.syn_id.astype(int) == ids.syn_id_ref.astype(int)).all()


def test_saved_results(study):
    tables, features, near, frame = study
    saved = pd.read_csv(OUT / "trials.csv")
    assert len(frame) == len(saved) == 27*8*10
    np.testing.assert_allclose(frame.gap_pct, saved.gap_pct, atol=1e-10)
    pairs = json.loads((OUT / "pairing.json").read_text(encoding="utf8"))
    assert [p["as_good"] for p in abl.swaps(tables, frame)] == [p["as_good"] for p in pairs]


def test_neighbor_control(study):
    tables, features, near, frame = study
    prepared = abl.smoothed_targets(tables, features)
    final = frame[frame.budget == 10].groupby(["split", "method"]).gap_pct.mean()
    for key, gap in abl.mean_gaps(prepared, near).items():
        assert gap == pytest.approx(final[key])
    # The fast path must agree with seq.plans on an arbitrary neighbor graph too.
    fake = abl.relabel(near, np.random.default_rng(7))
    slow = {}
    for split, name, method, ids in abl.all_plans(tables, features, fake, abl.SMOOTHED):
        y = abl.outcome(tables, split, name)
        slow.setdefault((split, method), []).append(100*(y[ids].min()-y.min())/y.min())
    fast = abl.mean_gaps(prepared, fake)
    assert {k: pytest.approx(np.mean(v)) for k, v in slow.items()} == fast
    draws = pd.read_csv(OUT / "neighbor_draws.csv")
    again = abl.neighbor_control(prepared, near, 2)
    pd.testing.assert_frame_equal(again, draws[draws.seed < 2].reset_index(drop=True))
