import random
import unittest
import framepatch as fp


class Window(unittest.TestCase):
    def scenario(self, seed):
        rng = random.Random(seed)
        step = 1 + seed % 5
        ids = list(range(seed, seed + rng.randint(1, 45)*step, step))
        length = rng.randint(1, len(ids))
        marks = {i: rng.choice("mmmmppppsi" if seed%4 else "pm") for i in ids}
        anchor = rng.choice(ids) if seed%2 else None
        only = seed%3 == 0
        data = dict(start=seed, end=ids[-1], total=len(ids), step=step,
                    missing=[i for i in ids if marks[i]=="m"],
                    small=[i for i in ids if marks[i]=="s"],
                    inspect=[i for i in ids if marks[i]=="i"])
        possible = []
        for k in range(len(ids)-length+1):
            group = ids[k:k+length]
            if anchor is not None and anchor not in group:
                continue
            if any(marks[i] in ("is" if only else "i") for i in group):
                continue
            fixes = [i for i in group if marks[i] != "p"]
            possible.append((len(fixes), [group[0],group[-1]], fixes))
        expected, bounds, fixes = min(possible, default=(None,None,[]))
        result = fp.minimum_repairs(data,length,only,anchor)
        self.assertEqual(result["budget"],expected)
        self.assertEqual(result["bounds"],bounds)
        self.assertEqual(result["retry"],fp.ranges(fixes))


for seed in range(501, 651):
    setattr(Window, f"test_window_{seed}", lambda self, n=seed: self.scenario(n))
