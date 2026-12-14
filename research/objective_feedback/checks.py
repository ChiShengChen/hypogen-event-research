"""Run python checks.py in this directory. Does not launch any model service."""

import unittest
import json
import numpy as np
import torch
from model import SEEDS, load, checksum, draw
from experiment import (
    reflect,
    contexts,
    residual,
    gram,
    grammar,
    target,
    infer,
    solve,
    OUT,
    prepare,
    REGIMES,
)
from randomized import haar
from score import read, losses
from language import ARMS_LM, call, decode, cases, NAMES
import zipfile
from transfer import split


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.d, cls.h = draw(24, torch.Generator().manual_seed(1), dtype=torch.float64)

    def test_equal_objective(self):
        d, h = self.d, self.h
        for name, v in contexts(d, h, torch.Generator().manual_seed(3)):
            self.assertTrue(torch.allclose(gram(d), gram(v), atol=1e-10), name)
            predicted = (
                (v[..., :-1] @ grammar().T.double() - v[..., -1:]).square().sum(1)
            )
            original = (
                (d[..., :-1] @ grammar().T.double() - d[..., -1:]).square().sum(1)
            )
            self.assertTrue(torch.allclose(predicted, original, atol=1e-10), name)

    def test_zero_and_aligned(self):
        r = torch.zeros_like(self.d[..., -1])
        self.assertTrue(torch.equal(reflect(self.d, r, target(self.d)), self.d))
        self.assertTrue(
            torch.equal(reflect(self.d, r + target(self.d), target(self.d)), self.d)
        )

    def test_gradient_and_decoder(self):
        r = residual(self.d, self.h)
        s = target(self.d)
        z = reflect(self.d, r, s)
        expected = s * torch.linalg.vector_norm(r, dim=1, keepdims=True)
        self.assertTrue(torch.allclose(expected, residual(z, self.h)))
        a = (self.d[:, :, :-1] * r[:, :, None]).sum(1)
        b = (z[:, :, :-1] * expected[:, :, None]).sum(1)
        self.assertTrue(torch.allclose(a, b, atol=1e-11))

    def test_orthogonal_sampling(self):
        U = haar(self.d, torch.Generator().manual_seed(80))
        self.assertTrue(
            torch.allclose(gram(U), torch.eye(12, dtype=U.dtype), atol=1e-10)
        )

    def test_exhaustive_control(self):
        pool = grammar()
        self.assertEqual(tuple(pool.unique(dim=0).shape), (1760, 12))
        z = solve(self.d)
        self.assertTrue(torch.all((z != 0).sum(-1) == 3))
        self.assertTrue(
            (
                losses(self.d.numpy(), z[-1].numpy())
                <= losses(self.d.numpy(), self.h.numpy()) + 1.0e-10
            ).all()
        )

    @torch.inference_mode()
    def test_records_and_weights(self):
        receipt = json.loads((OUT / "audit.json").read_text())
        for j, seed in enumerate(SEEDS):
            net = load(seed)
            self.assertFalse(any(p.requires_grad for p in net.parameters()))
            self.assertEqual(checksum(net), receipt["models"][str(seed)])
            d, _ = prepare("normal")
            rec = np.load(OUT / "normal.npz")["h"]
            self.assertTrue(
                np.array_equal(infer(net, d[:256]).numpy(), rec[j, 0, :256])
            )
            self.assertEqual(checksum(net), receipt["models"][str(seed)])
        for regime in REGIMES:
            d, truth, h, s = read(regime)
            self.assertTrue(((h != 0).sum(-1) == 3).all())
            self.assertTrue((losses(d, s[-1]) <= losses(d, h) + 1.0e-10).all())

    def test_disjoint_transfer(self):
        for name in ["wine", "wdbc", "digits"]:
            _, _, _, indices, test = split(name)
            self.assertEqual(len(np.unique(indices)), indices.size)
            self.assertFalse(np.intersect1d(indices, test).size)
            a = np.load(OUT / f"{name}.npz")
            self.assertTrue(
                np.array_equal(indices, a["bank"]) and np.array_equal(test, a["te"])
            )

    def test_archived_lm_calls(self):
        for p in range(12):
            initial = call(p, "initial")["answer"]
            self.assertTrue(all(decode(initial[name]) is not None for name in NAMES))
            for arm in ARMS_LM:
                self.assertEqual(call(p, arm, initial)["tool_events"], 0)
        with zipfile.ZipFile(OUT / "receipts.zip") as z:
            self.assertEqual(len([f for f in z.namelist() if f.startswith("p")]), 72)

    def test_no_extra_information(self):
        for packet in cases():
            for X, y, h in packet:
                self.assertEqual(np.count_nonzero(h), 3)
                self.assertTrue(np.all(np.abs(y - X @ h) <= 1))
                anchor = np.roll(h, 1)
                self.assertTrue(
                    np.array_equal(X.T @ (y - X @ anchor), X.T @ y - (X.T @ X) @ anchor)
                )


if __name__ == "__main__":
    unittest.main()
