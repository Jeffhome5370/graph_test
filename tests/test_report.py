import numpy as np
import pandas as pd
import pytest

import report

DOCS = report.exp.ROOT / "docs"
KEY = ["split", "design", "method", "budget"]


@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    out = tmp_path_factory.mktemp("results")
    report.run(out)
    return out


def test_saved_results(rebuilt):
    for name in ("trials.csv", "summary.csv"):
        pd.testing.assert_frame_equal(pd.read_csv(rebuilt/name, encoding="utf-8-sig"),
                                      pd.read_csv(DOCS/"results"/name, encoding="utf-8-sig"),
                                      check_exact=False, rtol=1e-10, atol=1e-10)


@pytest.mark.parametrize("folder,names,count", [
    ("study", report.STUDY, 13*7*20), ("sequence", report.SEQUENCE, 27*5*10),
    ("ablation", {"emphasis_cover": "uniform_elite"}, 27*10)])
def test_names_match_original_scripts(folder, names, count):
    ref = pd.read_csv(DOCS/folder/"trials.csv")
    ref["method"] = ref.method.map({old: new for new, old in names.items()})
    ref = ref.dropna(subset=["method"])
    both = pd.read_csv(DOCS/"results/trials.csv").merge(ref, on=KEY, suffixes=("", "_ref"))
    assert len(both) == len(ref) == count
    np.testing.assert_allclose(both.gap_pct, both.gap_pct_ref, atol=1e-10)
    np.testing.assert_array_equal(both.syn_id.fillna(-1), both.syn_id_ref.fillna(-1))


def test_lists_ignore_holdout_outcomes(monkeypatch, tmp_path):
    original = report.exp.load
    def changed(role):
        y = original(role)
        return y if role == "train" else y.iloc[:, ::-1].set_axis(y.columns, axis=1)
    monkeypatch.setattr(report.exp, "load", changed)
    frame, _ = report.run(tmp_path)
    saved = pd.read_csv(DOCS/"results/trials.csv")
    np.testing.assert_array_equal(frame.syn_id.astype(float).fillna(-1), saved.syn_id.fillna(-1))
