"""Supplementary checks for sequence.py: ablation, random neighbors, list swaps.

Run with python ablation.py. The two original studies are left untouched.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path

import numpy as np
import pandas as pd

import experiment as exp
import sequence as seq

SEEDS = 1000
# (recipe smoothing fraction, graph weight exponent, emphasize top ranks)
METHODS = {
    "plain_cover": (0, 0, False),
    "uniform_elite": (0, 0, True),
    **seq.METHODS,
}
SMOOTHED = {m: METHODS[m] for m in ("sequence", "uniform_sequence")}
SWAPPED = ("cover", "sharp", "elite", "sequence")
COLUMNS = "split design method budget syn_id and_count best optimum gap_pct".split()


def random_neighbors(n, k, rng):
    """k distinct random recipes per recipe, never the recipe itself."""
    keys = rng.random((n, n))
    np.fill_diagonal(keys, 2)
    return keys.argpartition(k, axis=1)[:, :k]


def relabel(near, rng):
    """Keep the shape of the neighbor graph (including in-degrees), shuffle its recipes."""
    order = rng.permutation(len(near))
    result = np.empty_like(near)
    result[order] = order[near]
    return result


def folds(tables, features):
    """Yield split, training table, targets. Leave-one-out drops the target first."""
    train = tables["train"]
    for name in train.index:
        yield "loo", train.drop(index=name), [name]
    for split in ("val", "test"):
        yield split, train, list(tables[split].index)


def outcome(tables, split, name):
    return tables["train" if split == "loo" else split].loc[name].to_numpy()


def all_plans(tables, features, near, methods):
    for split, train, targets in folds(tables, features):
        for name, method, ids in seq.plans(train, features, targets, near, methods):
            yield split, name, method, ids


def ablation(tables, features, near):
    rows = []
    for split, name, method, ids in all_plans(tables, features, near, METHODS):
        table = tables["train" if split == "loo" else split]
        rows.extend(seq.evaluate(split, table, [(name, method, ids)]))
    for split, _, targets in folds(tables, features):
        for name in targets:
            y = outcome(tables, split, name)
            for b, best in enumerate(exp.random_curve(y, seq.BUDGET), 1):
                rows.append((split, name, "random", b, None, None, best, y.min(),
                             100 * (best - y.min()) / y.min()))
    frame = pd.DataFrame(rows, columns=COLUMNS)
    frame[["syn_id", "and_count"]] = frame[["syn_id", "and_count"]].astype("Int64")
    return frame


def smoothed_targets(tables, features):
    """Everything about each target that does not depend on the neighbor graph."""
    train = tables["train"]
    ranks = train.rank(axis=1, pct=True, method="average").to_numpy()
    utility = .25*(1-ranks) + .75*np.exp(-ranks/.03)
    targets = []
    for split, fold, names in folds(tables, features):
        rows = train.index.get_indexer(fold.index)
        for name in names:
            w = exp.weights(features.loc[fold.index], features.loc[name], exp.FEATURES)
            targets.append((split, rows, w, outcome(tables, split, name)))
    return utility, targets


def mean_gaps(prepared, near):
    """Mean ten-query gap per split. Same lists as seq.plans, without repeated ranking."""
    utility, targets = prepared
    smooth = utility[:, near].mean(axis=2)
    gaps = {}
    for method, (fraction, power, _) in SMOOTHED.items():
        loss = 1 - ((1-fraction)*utility + fraction*smooth)
        for split, rows, w, y in targets:
            weights = w**power
            ids = exp.select(loss[rows], weights/weights.sum(), True, seq.BUDGET)
            gaps.setdefault((split, method), []).append(100 * (y[ids].min() - y.min()) / y.min())
    return {key: float(np.mean(values)) for key, values in gaps.items()}


def draw(prepared, near, seed):
    rng = np.random.default_rng(seed)
    n, k = near.shape
    return [(control, seed, split, method, gap)
            for control, fake in (("random", random_neighbors(n, k, rng)),
                                  ("relabeled", relabel(near, rng)))
            for (split, method), gap in mean_gaps(prepared, fake).items()]


def neighbor_control(prepared, near, seeds, jobs=1):
    task = partial(draw, prepared, near)
    if jobs == 1:
        parts = list(map(task, range(seeds)))
    else:
        with ProcessPoolExecutor(jobs) as pool:
            parts = list(pool.map(task, range(seeds), chunksize=10))
    return pd.DataFrame([row for part in parts for row in part],
                        columns=["control", "seed", "split", "method", "gap_pct"])


def summarize_control(draws, actual):
    rows = []
    for (split, method, control), g in draws.groupby(["split", "method", "control"]):
        real, x = actual[split, method], g.gap_pct.to_numpy()
        rows.append((split, method, control, real, x.mean(), np.median(x),
                     *np.percentile(x, [2.5, 97.5]), int((x <= real + 1e-12).sum()), len(x)))
    return pd.DataFrame(rows, columns=["split", "method", "control", "hamming", "control_mean",
                                       "control_median", "control_p2.5", "control_p97.5",
                                       "control_as_good", "draws"])


def swaps(tables, frame):
    """Reassign the fixed lists among the test designs. Same diagnostic as experiment.py."""
    data, test = tables["test"], frame[frame.split == "test"]
    lists = {name: {m: g.sort_values("budget").syn_id.to_numpy(dtype=int)
                    for m, g in rows.groupby("method") if m != "random"}
             for name, rows in test.groupby("design")}
    return [exp.pairing(data, lists, m, seq.BUDGET) for m in SWAPPED]


def run(out, seeds=SEEDS, jobs=1):
    tables = {role: exp.load(role) for role in ("train", "val", "test")}
    features = pd.DataFrame.from_dict(
        {n: exp.describe(g)[0] for n, g in exp.load_design_graphs().items()}, orient="index")
    near = seq.neighbors(np.asarray(exp.load_recipe_table()))
    out.mkdir(parents=True, exist_ok=True)

    frame = ablation(tables, features, near)
    final = frame[frame.budget == seq.BUDGET]
    summary = final.groupby(["split", "method"]).gap_pct.agg(["mean", "median"])
    frame.to_csv(out / "trials.csv", index=False)
    summary.to_csv(out / "summary.csv")
    print(summary["mean"].unstack("split").round(4))

    pairs = swaps(tables, frame)
    (out / "pairing.json").write_text(json.dumps(pairs, indent=2), encoding="utf8")
    for p in pairs:
        print(f"{p['method']:9s} own {p['observed']:.4f}  swapped {p['shuffled']:.4f}  "
              f"as good {p['as_good']}/{p['total']}")

    prepared = smoothed_targets(tables, features)
    draws = neighbor_control(prepared, near, seeds, jobs)
    control = summarize_control(draws, mean_gaps(prepared, near))
    draws.to_csv(out / "neighbor_draws.csv", index=False)
    control.to_csv(out / "neighbor_control.csv", index=False)
    print(control.round(4).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=exp.ROOT / "docs/ablation")
    parser.add_argument("--seeds", type=int, default=SEEDS, help="Random neighbor graphs per control")
    parser.add_argument("--jobs", type=int, default=1, help="Worker processes for the random graphs")
    args = parser.parse_args()
    if args.seeds < 1 or args.jobs < 1:
        parser.error("--seeds and --jobs must be positive")
    run(args.out, args.seeds, args.jobs)
