import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import sequence as seq


class SequenceTests(unittest.TestCase):
    def test_neighbors(self):
        ops = np.array([[0, 0], [0, 1], [1, 0], [0, 0]])
        self.assertEqual(seq.neighbors(ops, 2).tolist(), [[3, 1], [0, 3], [0, 3], [0, 1]])

    def test_train_only(self):
        load = seq.exp.load
        def guarded(role):
            self.assertEqual(role, "train")
            return load(role)
        output = io.StringIO()
        with patch.object(seq.exp, "load", guarded), redirect_stdout(output):
            seq.run(None, "jpeg")
        ids = [int(line.split()[1][1:]) for line in output.getvalue().splitlines()]
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(len(ids), 10)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                seq.run(Path(tmp))
            df = pd.read_csv(Path(tmp)/"trials.csv")
            pd.testing.assert_frame_equal(df, pd.read_csv(seq.exp.ROOT/"docs/sequence/trials.csv"))
        old = pd.read_csv(seq.exp.ROOT/"docs/study/trials.csv")
        self.assertEqual(len(df), 27*len(seq.METHODS)*10)
        for split, group in df.groupby("split"):
            data = seq.exp.load("train" if split == "loo" else split)
            for (name, method), rows in group.groupby(["design", "method"]):
                self.assertEqual(len(rows), 10)
                self.assertEqual(rows.syn_id.nunique(), 10)
                y = data.loc[name]
                expected = y.loc[rows.syn_id].cummin().to_numpy()
                np.testing.assert_array_equal(rows.best, expected)
                np.testing.assert_allclose(rows.gap_pct, 100*(expected-y.min())/y.min())
                if split != "loo" and method == "cover":
                    ref = old[(old.design == name) & (old.method == method)]
                    np.testing.assert_array_equal(rows.syn_id, ref.syn_id.iloc[:10])
