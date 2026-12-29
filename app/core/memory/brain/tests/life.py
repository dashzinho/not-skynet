"""A made-up life, to try the brain's shape on: themes within wider ones, pages, and conversations that touch a few pages
of a theme and now and then a stray one. What belongs together is known here, so a shape can be called right or wrong."""
import random


class Life:
    def __init__(self, seed, wide=5, themes=3, size=5, stray=0.2):
        self.rnd, self.stray, self.theme, self.wide = random.Random(seed), stray, {}, {}
        for w in range(wide):
            for t in range(self.rnd.randint(1, themes)):
                pages = {f"p{w}-{t}-{n}" for n in range(self.rnd.randint(2, size))}
                self.theme[f"{w}-{t}"] = pages
                self.wide.setdefault(str(w), set()).update(pages)
        self.pages = sorted(set().union(*self.theme.values()))
        self.weight = {t: self.rnd.uniform(0.3, 1.5) for t in self.theme}

    def talk(self):
        t = self.rnd.choices(list(self.theme), [self.weight[x] for x in self.theme])[0]
        near, own = sorted(self.wide[t.split("-")[0]]), sorted(self.theme[t])
        use = set()
        for _ in range(self.rnd.randint(2, 5)):
            r = self.rnd.random()
            use.add(self.rnd.choice(self.pages if r < self.stray else near if r < self.stray + 0.15 else own))
        return use if len(use) > 1 else self.talk()

    def talks(self, n):
        return [self.talk() for _ in range(n)]

    # ---------- shapes to compare ----------
    def shuffled(self):
        """As many groups of the same sizes, filled by chance."""
        left = self.pages[:]
        self.rnd.shuffle(left)
        return {t: {left.pop() for _ in p} for t, p in self.theme.items()}

    def halved(self):
        out = {}
        for t, p in self.theme.items():
            p = sorted(p)
            out |= {f"{t}a": set(p[::2]), f"{t}b": set(p[1::2])} if len(p) > 3 else {t: set(p)}
        return out

    def kinds(self, n=6):
        """Fixed kinds that have nothing to do with the themes, as people, topics and projects have not."""
        out = {}
        for p in self.pages:
            out.setdefault(str(self.rnd.randrange(n)), set()).add(p)
        return out

    def misplaced(self, n=1):
        out = {t: set(p) for t, p in self.theme.items()}
        for _ in range(n):
            a, b = self.rnd.sample(sorted(out), 2)
            if out[a]:
                p = self.rnd.choice(sorted(out[a]))
                out[a].discard(p)
                out[b].add(p)
        return out
