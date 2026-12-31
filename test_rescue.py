"""Check the linear planner against every possible window in small sequences."""
import random
import unittest
import framepatch as fp


class Rescue(unittest.TestCase):
    def run_case(self, seed):
        rng = random.Random(seed)
        step = rng.randint(1, 5)
        ids = list(range(seed, seed + rng.randint(1, 35) * step, step))
        marks = {i: rng.choice("ppmmsi") for i in ids}
        budget, only = seed % 8, bool(seed % 2)
        anchor = rng.choice(ids) if seed % 3 else None
        result = dict(start=seed, end=ids[-1], step=step,
                      missing=[i for i in ids if marks[i] == "m"],
                      small=[i for i in ids if marks[i] == "s"],
                      inspect=[i for i in ids if marks[i] == "i"])
        choices = []
        for a in range(len(ids)):
            for b in range(a+1, len(ids)+1):
                group = ids[a:b]
                if anchor is not None and anchor not in group:
                    continue
                if any(marks[i] in ("is" if only else "i") for i in group):
                    continue
                fixes = [i for i in group if marks[i] != "p"]
                if len(fixes) <= budget:
                    choices.append((-len(group), len(fixes), group, fixes))
        _, _, group, fixes = min(choices, default=(0, 0, [], []))
        fp.set_rescue(result, budget, only, anchor)
        w = result["rescue"]
        self.assertEqual(w["bounds"], [group[0], group[-1]] if group else None)
        self.assertEqual(w["samples"], len(group))
        self.assertEqual(w["repairs"], len(fixes))
        self.assertEqual(w["retry"], fp.ranges(fixes))
        jobs = fp.batches(result, 3, 12, only)
        self.assertEqual(sum(j["count"] for j in jobs), len(fixes))
        self.assertEqual(",".join(j["argument"] for j in fp.batches(result, 100, 2048, only)),
                         fp.plan(result))


for seed in range(301, 501):
    setattr(Rescue, f"test_{seed}", lambda self, n=seed: self.run_case(n))
