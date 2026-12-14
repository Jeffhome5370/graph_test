"""Offline recommendation for unseen AIGs. Run with python experiment.py."""
from pathlib import Path
import argparse
import hashlib
from itertools import permutations
import json
import platform
import time

import numpy as np
import pandas as pd
import torch

from dataset_tools.data import OPENABC_DIR, load_design_graphs, load_recipe_table

ROOT = Path(__file__).resolve().parent
LIMIT = 20
FEATURES = ["log_nodes", "input_share", "output_share", "branch_share",
            "log_depth", "relative_depth", "inversion_share", "double_inversion"]
METHODS = {"global": ([], False), "size": (FEATURES[:1], False),
           "graph": (FEATURES, False), "plain_cover": ([], True),
           "cover": (FEATURES, True), "unsigned": (FEATURES[:-2], False)}


def describe(g):
    """Process the supplied topologically numbered AIG in signal direction."""
    kinds = np.asarray(g["node_type"])
    dst, src = np.asarray(g["edge_index"])
    inverted = np.asarray(g["edge_type"])
    n = len(kinds)
    if np.any(src >= dst) or np.any(src < 0) or np.any(dst >= n):
        raise ValueError("Require topological numbering: source < receiver")
    if not np.array_equal(np.bincount(dst, minlength=n), kinds):
        raise ValueError("Input/output/AND must have 0/1/2 incoming edges")
    # Group the two predecessors of each gate, independent of edge order.
    order = dst.argsort(kind="stable")
    parents = src[order].tolist()
    flags = inverted[order].tolist()
    depth, previous = [0] * n, [-1] * n
    j = 0
    for v, degree in enumerate(kinds.tolist()):
        if degree:
            u = parents[j]
            if degree == 2 and depth[parents[j + 1]] > depth[u]:
                u = parents[j + 1]
            depth[v] = depth[u] + 1
            previous[v] = u
            j += degree
    outputs = np.flatnonzero(kinds == 1)
    gates = kinds == 2
    end = int(max(outputs, key=depth.__getitem__))
    length = depth[end]
    fanout = np.bincount(src, minlength=n)
    neg = np.bincount(dst, weights=inverted, minlength=n)
    # Retain a four-level input cone for inspection near a longest path.
    anchor = previous[end]
    for _ in range(max(0, length // 3 - 1)):
        anchor = previous[anchor]
    start = kinds.cumsum() - kinds

    def cone(v, levels):
        children = []
        if levels:
            for pos in range(start[v], start[v] + kinds[v]):
                children.append([flags[pos], cone(parents[pos], levels - 1)])
        return [int(v), int(kinds[v]), depth[v], int(fanout[v]), children]

    return dict(nodes=n, edges=len(dst), depth=length, log_nodes=np.log(n),
                input_share=float((kinds == 0).mean()), output_share=len(outputs)/n,
                branch_share=float((fanout[gates] >= 2).mean()),
                log_depth=np.log1p(length),
                relative_depth=float(np.mean(np.asarray(depth)[gates])/length),
                inversion_share=float(inverted.mean()),
                double_inversion=float((neg[gates] == 2).mean())), cone(anchor, 3)


def weights(train, query, columns):
    if not columns:
        return np.full(len(train), 1 / len(train))
    x = train[columns].to_numpy(dtype=float)
    sd = x.std(axis=0)
    delta = (x - query[columns].to_numpy(dtype=float)) / np.where(sd > 0, sd, 1)
    w = 1 / (1 + np.mean(delta**2, axis=1))
    return w / w.sum()


def select(ranks, w, cover, k=LIMIT):
    """No access to target outcomes. Break ties by mean rank, then synID."""
    score = (w[:, None] * ranks).sum(axis=0)
    order = score.argsort(kind="stable")
    if not cover:
        return order[:k]
    chosen = []
    best = np.ones((len(w), 1))
    for _ in range(k):
        gain = (w[:, None] * np.maximum(best - ranks, 0)).sum(axis=0)
        gain[chosen] = -1
        idx = order[np.argmax(gain[order])]
        chosen.append(idx)
        best = np.minimum(best, ranks[:, idx:idx+1])
    return np.asarray(chosen)


def random_curve(y, k=LIMIT):
    """Exact E[min] for uniform sampling without replacement, including ties."""
    sorted_y = np.sort(y)
    n = len(y)
    # P(minimum zero-based position >= i) = C(n-i,b) / C(n,b).
    survival = np.ones(n)
    result = []
    for b in range(k):
        survival *= np.maximum(n - np.arange(n) - b, 0) / (n - b)
        result.append(sorted_y[0] + np.diff(sorted_y) @ survival[1:])
    return np.array(result)


def load(role):
    table = pd.read_csv(OPENABC_DIR / "splits/set2" / (role + ".csv"),
                        usecols=["design", "syn_id", "and_count"])
    matrix = table.pivot(index="design", columns="syn_id", values="and_count")
    if list(matrix.columns) != list(range(1500)) or matrix.isna().any().any() or (matrix <= 0).any().any():
        raise ValueError("Expected all 1500 measured AND counts per design")
    return matrix.sort_index()


def pairing(data, plans, method, budget=10):
    """Reassign the fixed shortlists to every possible ordering of test designs."""
    ids = np.array([plans[name][method][:budget] for name in data.index])
    y = data.to_numpy()
    optimum = y.min(axis=1, keepdims=True)
    costs = 100 * (y[:, ids].min(axis=2) - optimum) / optimum
    observed = np.diag(costs).mean()
    n = len(data)
    if n > 9:
        raise ValueError("Exhaustive diagnostic is limited to nine designs")
    assignments = np.array(list(permutations(range(n))), dtype=np.int16)
    gaps = costs[np.arange(n), assignments].mean(axis=1)
    return dict(method=method, budget=budget, observed=observed, shuffled=gaps.mean(),
                as_good=int((gaps <= observed + 1e-12).sum()), total=len(gaps),
                designs=list(data.index), matrix=costs.tolist())


def make_plans():
    """Compute every shortlist without opening either holdout table."""
    train = load("train")
    ranks = train.rank(axis=1, method="average", pct=True).to_numpy()
    features, cones = {}, {}
    for name, graph in sorted(load_design_graphs().items()):
        features[name], cones[name] = describe(graph)
    x = pd.DataFrame.from_dict(features, orient="index")
    reference = x.loc[train.index]
    plans, records = {}, []
    for name in x.index.difference(train.index):
        plans[name] = {}
        for method, (cols, cover) in METHODS.items():
            w = weights(reference, x.loc[name], cols)
            ids = select(ranks, w, cover)
            plans[name][method] = ids
            records.extend((name, method, ref, a) for ref, a in zip(train.index, w))

    # Integer half-ranks let the browser independently replay selection.
    half_ranks = dict(zip(train.index, np.rint(2 * ranks * ranks.shape[1]).astype(int).tolist()))
    return plans, records, features, cones, half_ranks


def recommend(name, method, budget):
    plans, records, features, _, _ = make_plans()
    if name not in plans:
        raise ValueError("Choose a held-out design: " + ", ".join(plans))
    refs = {ref: float(w) for n, m, ref, w in records if n == name and m == method}
    recipes = load_recipe_table().tolist()
    return dict(design=name, method=method, features=features[name],
                weights=dict(sorted(refs.items(), key=lambda item: -item[1])),
                shortlist=[dict(syn_id=int(i), operations=recipes[i])
                           for i in plans[name][method][:budget]])


def run(out):
    start = time.perf_counter()
    plans, records, features, cones, half_ranks = make_plans()
    x = pd.DataFrame.from_dict(features, orient="index")
    out.mkdir(exist_ok=True, parents=True)
    x.to_csv(out / "features.csv", index_label="design")
    pd.DataFrame(records, columns=["design", "method", "reference", "weight"]).to_csv(
        out / "weights.csv", index=False)
    rows, examples = [], {}
    recipes = load_recipe_table().tolist()
    for role in ("val", "test"):
        data = load(role)
        if role == "test":
            checks = [pairing(data, plans, m) for m in ("cover", "graph")]
            (out / "pairing.json").write_text(json.dumps(checks, indent=2), encoding="utf8")
        for name, row in data.iterrows():
            if name not in plans or name in examples:
                raise ValueError("Invalid set2 design split")
            y = row.to_numpy()
            optimum = int(y.min())
            examples[name] = dict(role=role, optimum=optimum, oracle=int(y.argmin()),
                                  features=features[name], cone=cones[name], choices={})
            for method, ids in [*plans[name].items(), ("random", None)]:
                best = random_curve(y) if ids is None else np.minimum.accumulate(y[ids])
                if ids is not None:
                    examples[name]["choices"][method] = [
                        [int(i), int(y[i]), recipes[i]] for i in ids]
                for b, count in enumerate(best, 1):
                    i = ids[b-1] if ids is not None else None
                    rows.append([role, name, method, b, i, y[i] if i is not None else None,
                                 count, optimum, 100*(count-optimum)/optimum])
    if set(examples) != set(plans):
        raise ValueError("Evaluation designs do not match graph cache")
    df = pd.DataFrame(rows, columns=["split", "design", "method", "budget", "syn_id",
                                     "and_count", "best", "optimum", "gap_pct"])
    df[["syn_id", "and_count"]] = df[["syn_id", "and_count"]].astype("Int64")
    df.to_csv(out / "trials.csv", index=False)
    summary = df.groupby(["split", "method", "budget"]).gap_pct.agg(["mean", "median"])
    summary.to_csv(out / "summary.csv")
    print(summary["mean"].unstack()[[1, 3, 5, 10, 20]].round(5))
    web = dict(examples=examples, weights=records, checks=checks, halfRanks=half_ranks,
               curves=summary["mean"].unstack().loc["test"].T.to_dict("list"),
               random={n: g.gap_pct.tolist() for n, g in df[df.method == "random"].groupby("design")})
    (out / "data.js").write_text("window.STUDY=" + json.dumps(web, allow_nan=False,
                                  separators=(",", ":")) + ";\n", encoding="utf8")
    inputs = [OPENABC_DIR / f for f in ("design_graphs.pt", "synthID2Vec.pickle")]
    inputs += sorted((OPENABC_DIR / "splits/set2").glob("*.csv"))
    manifest = dict(python=platform.python_version(), torch=torch.__version__,
                    numpy=np.__version__, pandas=pd.__version__, system=platform.system(),
                    seconds=time.perf_counter()-start, limit=LIMIT, methods=METHODS,
                    sha256={str(p.relative_to(ROOT).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [*inputs, Path(__file__).resolve()]})
    (out / "run.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path, default=ROOT / "docs/study")
    mode.add_argument("--recommend", metavar="DESIGN", help="Print a list without holdout labels")
    parser.add_argument("--method", choices=METHODS)
    parser.add_argument("--budget", type=int, choices=range(1, LIMIT+1))
    args = parser.parse_args()
    if args.recommend is not None:
        try:
            answer = recommend(args.recommend, args.method or "cover", args.budget or 10)
        except ValueError as exc:
            parser.error(str(exc))
        for ref, w in answer["weights"].items():
            print(f"{ref:18s} {w:7.2%}")
        print(f"\n{answer['design']} / {answer['method']}")
        for pos, item in enumerate(answer["shortlist"], 1):
            print(f"{pos:2d}. #{item['syn_id']:4d}  ", *item["operations"])
    elif args.method is not None or args.budget is not None:
        parser.error("--method and --budget require --recommend DESIGN")
    else:
        run(args.out)
