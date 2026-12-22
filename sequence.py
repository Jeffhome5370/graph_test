"""Offline graph and recipe recommendation. Keep the original study reproducible."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import experiment as exp

BUDGET = 10
# (recipe smoothing fraction, graph weight exponent, emphasize top ranks)
METHODS = {
    "cover": (0, 1, False),
    "sharp": (0, 2, False),
    "elite": (0, 2, True),
    "uniform_sequence": (.5, 0, True),
    "sequence": (.5, 2, True),
}


def neighbors(ops, k=20):
    """Most matching positions first, then smaller syn_id. Exclude self."""
    if not 0 < k < len(ops):
        raise ValueError("Invalid neighborhood size")
    matches = np.zeros((len(ops), len(ops)), dtype=np.int32)
    for column in ops.T:
        matches += column[:, None] == column
    np.fill_diagonal(matches, -1)
    return (-matches).argsort(axis=1, kind="stable")[:, :k]


def plans(train, features, targets, near, methods=METHODS):
    ranks = train.rank(axis=1, pct=True, method="average").to_numpy()
    utilities = {False: 1 - ranks, True: .25*(1-ranks) + .75*np.exp(-ranks/.03)}
    smooth = {key: u[:, near].mean(axis=2) for key, u in utilities.items()}
    for name in targets:
        if name in train.index:
            raise ValueError("Target included in training")
        w = exp.weights(features.loc[train.index], features.loc[name], exp.FEATURES)
        for method, (fraction, power, elite) in methods.items():
            utility = (1-fraction)*utilities[elite] + fraction*smooth[elite]
            weights = w**power
            loss = ranks if not elite and not fraction else 1-utility
            ids = exp.select(loss, weights/weights.sum(), True, BUDGET)
            yield name, method, ids


def evaluate(split, data, selections):
    for name, method, ids in selections:
        y = data.loc[name].to_numpy()
        optimum = int(y.min())
        for b, (idx, best) in enumerate(zip(ids, np.minimum.accumulate(y[ids])), 1):
            yield (split, name, method, b, idx, y[idx], best, optimum,
                   100*(best-optimum)/optimum)


def run(out, recommend=None, method="sequence"):
    train = exp.load("train")
    features = pd.DataFrame.from_dict(
        {n: exp.describe(g)[0] for n, g in exp.load_design_graphs().items()}, orient="index")
    ops = np.asarray(exp.load_recipe_table())
    near = neighbors(ops)
    targets = features.index.difference(train.index)
    if recommend is not None:
        if recommend not in targets:
            raise ValueError("Choose one of " + ", ".join(targets))
        ids = next(plans(train, features, [recommend], near, {method: METHODS[method]}))[2]
        for pos, idx in enumerate(ids, 1):
            print(f"{pos:2d}. #{idx}", *ops[idx])
        return
    # Freeze all held-out lists before loading their outcomes.
    fixed = list(plans(train, features, targets, near))
    rows = []
    for name in train.index:
        fold = train.drop(index=name)
        rows.extend(evaluate("loo", train, plans(fold, features, [name], near)))
    for role in ("val", "test"):
        data = exp.load(role)
        rows.extend(evaluate(role, data, [p for p in fixed if p[0] in data.index]))
    frame = pd.DataFrame(rows, columns="split design method budget syn_id and_count best optimum gap_pct".split())
    final = frame[frame.budget == BUDGET]
    table = final.groupby(["split", "method"]).gap_pct.agg(["mean", "median"])
    print(table.round(6))
    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / "trials.csv", index=False)
    table.to_csv(out / "summary.csv")
    final.pivot(index=["split","design"], columns="method", values="best").to_csv(out / "gates.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=exp.ROOT / "docs/sequence")
    parser.add_argument("--recommend", metavar="DESIGN")
    parser.add_argument("--method", choices=METHODS, default="sequence")
    args = parser.parse_args()
    run(args.out, args.recommend, args.method)
