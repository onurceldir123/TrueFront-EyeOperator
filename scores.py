import os, sys

if getattr(sys, 'frozen', False):
    _base = os.path.dirname(sys.executable)
else:
    _base = os.path.dirname(os.path.abspath(__file__))

SCORE_FILE = os.path.join(_base, "scores.txt")


def save_score(name, score):
    if score <= 0:
        return
    entries = load_scores()
    entries.append((name.strip() or "Anonim", int(score)))
    entries.sort(key=lambda x: x[1], reverse=True)
    try:
        with open(SCORE_FILE, "w", encoding="utf-8") as f:
            for n, s in entries[:20]:
                f.write(f"{n}\t{s}\n")
    except Exception:
        pass


def load_scores():
    if not os.path.exists(SCORE_FILE):
        return []
    entries = []
    try:
        with open(SCORE_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "\t" in line:
                    n, _, s = line.partition("\t")
                    try:
                        entries.append((n, int(s)))
                    except ValueError:
                        pass
    except Exception:
        pass
    entries.sort(key=lambda x: x[1], reverse=True)
    return entries
