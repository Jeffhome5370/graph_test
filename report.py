"""One set of tables and demo data for every method. Run with python report.py.

The recommender itself is sequence.py. This script only names each comparison by
what it removes from (or keeps of) that method and evaluates 1 to 20 queries.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import ablation as abl
import experiment as exp
import sequence as seq

ALL = exp.FEATURES
# key: (label, group, features, weight power, emphasize top ranks, smoothing, complementary)
METHODS = {
    "full": ("本研究方法", "full", ALL, 2, True, .5, True),
    "no_graph": ("移除電路加權", "remove", [], 1, True, .5, True),
    "no_neighbor": ("移除流程近鄰", "remove", ALL, 2, True, 0, True),
    "no_emphasis": ("移除前段強調", "remove", ALL, 2, False, .5, True),
    "no_cover": ("移除互補選擇", "remove", ALL, 2, True, .5, False),
    "cover": ("只用互補選擇", "simple", [], 1, False, 0, True),
    "graph_cover": ("電路加權＋互補", "simple", ALL, 2, False, 0, True),
    "emphasis_cover": ("前段強調＋互補", "simple", [], 1, True, 0, True),
    "graph1_cover": ("電路加權（不平方）＋互補", "simple", ALL, 1, False, 0, True),
    "rank": ("等權排序", "baseline", [], 1, False, 0, False),
    "size_rank": ("僅規模排序", "baseline", ALL[:1], 1, False, 0, False),
    "graph_rank": ("圖加權排序", "baseline", ALL, 1, False, 0, False),
    "unsigned_rank": ("圖加權排序（無反相）", "baseline", ALL[:-2], 1, False, 0, False),
}
RANDOM = ("隨機抽樣", "baseline")
# The same methods under the names used by the scripts that first computed them.
STUDY = {"cover": "plain_cover", "graph1_cover": "cover", "rank": "global", "size_rank": "size",
         "graph_rank": "graph", "unsigned_rank": "unsigned", "random": "random"}
SEQUENCE = {"full": "sequence", "no_graph": "uniform_sequence", "no_neighbor": "elite",
            "graph_cover": "sharp", "graph1_cover": "cover"}


def shortlists(train, features, targets, near):
    """Yield target, method and 20 recipes. Never sees a target outcome."""
    ranks = train.rank(axis=1, pct=True, method="average").to_numpy()
    utility = {False: 1-ranks, True: .25*(1-ranks) + .75*np.exp(-ranks/.03)}
    smooth = {key: u[:, near].mean(axis=2) for key, u in utility.items()}
    for name in targets:
        if name in train.index:
            raise ValueError("Target included in training")
        for method, (_, _, columns, power, emphasis, fraction, cover) in METHODS.items():
            w = exp.weights(features.loc[train.index], features.loc[name], columns)**power
            w = w/w.sum()
            loss = ranks if not emphasis and not fraction else \
                1 - ((1-fraction)*utility[emphasis] + fraction*smooth[emphasis])
            yield name, method, exp.select(loss, w, cover)


def run(out):
    tables = {role: exp.load(role) for role in ("train", "val", "test")}
    graphs = exp.load_design_graphs()
    described = {n: exp.describe(g) for n, g in sorted(graphs.items())}
    features = pd.DataFrame.from_dict({n: d[0] for n, d in described.items()}, orient="index")
    ops = np.asarray(exp.load_recipe_table())
    near = seq.neighbors(ops)
    rows, examples = [], {}
    for split, train, targets in abl.folds(tables, features):
        for name in targets:
            y = abl.outcome(tables, split, name)
            low = y.min()
            rows.extend((split, name, "random", b, None, None, best, low, 100*(best-low)/low)
                        for b, best in enumerate(exp.random_curve(y), 1))
            if split != "loo":
                gates = int((np.asarray(graphs[name]["node_type"]) == 2).sum())
                examples[name] = dict(role=split, gates=gates, optimum=int(low),
                                      depth=described[name][0]["depth"], cone=described[name][1], choices={})
        for name, method, ids in shortlists(train, features, targets, near):
            y = abl.outcome(tables, split, name)
            low = y.min()
            rows.extend((split, name, method, b, i, y[i], best, low, 100*(best-low)/low)
                        for b, (i, best) in enumerate(zip(ids, np.minimum.accumulate(y[ids])), 1))
            if split != "loo":
                examples[name]["choices"][method] = [[int(i), int(y[i])] for i in ids]
    frame = pd.DataFrame(rows, columns=abl.COLUMNS)
    frame[["syn_id", "and_count"]] = frame[["syn_id", "and_count"]].astype("Int64")
    labels = {m: v[0] for m, v in METHODS.items()} | {"random": RANDOM[0]}
    summary = frame.groupby(["method", "budget", "split"]).gap_pct.agg(["mean", "median"]).unstack("split")
    summary.columns = [f"{split}_{stat}" for stat, split in summary.columns]
    summary = summary.reset_index()
    summary.insert(1, "label", summary.method.map(labels))
    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / "trials.csv", index=False)
    summary.to_csv(out / "summary.csv", index=False, encoding="utf-8-sig")

    means = {s: {m: g.sort_values("budget")[f"{s}_mean"].tolist() for m, g in summary.groupby("method")}
             for s in ("val", "test")}
    web = dict(examples=examples, means=means,
               methods={m: dict(label=v[0], group=v[1]) for m, v in METHODS.items()}
               | {"random": dict(label=RANDOM[0], group=RANDOM[1])})
    (out / "data.js").write_text("window.STUDY=" + json.dumps(web, ensure_ascii=False, allow_nan=False,
                                  separators=(",", ":")) + ";\n", encoding="utf8")
    return frame, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=exp.ROOT / "docs/results")
    _, table = run(parser.parse_args().out)
    print(table[table.budget.isin([5, 10, 20])].drop(columns="label").round(4).to_string(index=False))
