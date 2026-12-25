"""Score the takes of a script: words, sentence endings, length. No GPU, no LLM.

  .venv-checks/bin/python score.py <spec.json> <takes-dir> [--model small.en] [--report FILE]

spec.json is narrate.py's file: {"ref", "prompt", "prompt_text", "lines": [{"id", "text", "max_s"}]}.
ending.py must sit beside this script. Prints one row per take, then the best take for each line and
which lines failed. --report FILE writes those two summary lines, which is how pipeline.py reads them.

A take passes when it says the line's words, every statement ends below where it started (a real
question may rise), and it fits its scene. Small models mishear the first word of a clip, so a line
that fails on words alone is worth rerunning with --model medium.en before you reject the take.
"""
import argparse, glob, json, os, re, sys
from pathlib import Path
import numpy as np, soundfile as sf
from faster_whisper import WhisperModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ending import track

ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                   "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def NORM(s):
    """Letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def fold(words):
    """[(word, first, last)]: spoken numbers become digits, because Whisper writes "two hundred" as "200".

    first and last index into words, so a number that took several words keeps its start and end.
    """
    out, num = [], None                  # num = [thousands, rest, first, last, last part was a unit or teen]
    def close():
        nonlocal num
        if num: out.append((str(num[0] + num[1]), num[2], num[3])); num = None
    for i, w in enumerate(words):
        parts = [NORM(p) for p in w.split("-")]
        if not all(p in ONES or p in TENS or p in ("hundred", "thousand") for p in parts):
            close(); out.append((NORM(w), i, i)); continue
        for p in parts:
            if p in ("hundred", "thousand") and num:
                if p == "hundred": num[1] *= 100
                else: num[0], num[1] = num[1] * 1000, 0
                num[4] = False
            elif p in ("hundred", "thousand"):
                num = [0, 100 if p == "hundred" else 1000, i, i, False]
            else:
                v = ONES.get(p, TENS.get(p))
                if num and (num[4] or (p in TENS and num[1] % 100)): close()   # "one two" is two numbers
                num = num or [0, 0, i, i, False]
                num[1] += v; num[4] = p in ONES
            num[3] = i
        if re.search(r"[.,!?;:]$", w): close()
    close()
    return out


FALLS, RISES = -1.0, 1.0        # a statement must end at least this far below, and not move back up


def to16k(y, sr):
    """Mono 16 kHz float, handed straight to Whisper so PyAV never decodes the file."""
    if y.ndim > 1:
        y = y.mean(1)
    return np.interp(np.arange(0, len(y) / sr, 1 / 16000), np.arange(len(y)) / sr, y).astype("float32")


def spoken_s(y):
    """Seconds of actual speech, ignoring leading and trailing silence."""
    h = 480
    r = np.sqrt((y[:len(y) // h * h].reshape(-1, h) ** 2).mean(1))
    on = np.flatnonzero(r > r.max() * .02)
    return (on[-1] - on[0]) / 100 if on.size else 0.0


def score_take(path, sents, model):
    y, sr = sf.read(path)
    y = y.mean(1) if y.ndim > 1 else y
    t, st, ok, med = track(y, sr)
    segs, _ = model.transcribe(to16k(y, sr), beam_size=5, word_timestamps=True)
    W = [w for q in segs for w in q.words]
    exp = [[w for w, _, _ in fold(q.split())] for q in sents]
    got = fold([w.word.strip() for w in W])
    r = dict(file=os.path.basename(path), spoken=round(spoken_s(y), 2), words=[g[0] for g in got] == sum(exp, []),
             heard=" ".join(w.word.strip() for w in W), ends=[])
    i = 0
    if r["words"]:                       # word times only line up with the script when they match
        for q, words in zip(sents, exp):
            n = len(words)
            a, z = W[got[i][1]].start, W[got[i + n - 1][2]].end
            nxt = W[got[i + n][1]].start if i + n < len(got) else z + .3
            i += n
            m = ok & (t >= a) & (t <= min(z + .12, nxt))
            P, T = st[m], t[m]
            if len(P) < 8:
                r["ends"].append(None); continue
            j = T > T[-1] - .35                      # the last .35s of the sentence
            Q = P[j]; h = max(3, len(Q) // 3)
            end = float(np.median(Q[-h:]))
            r["ends"].append((round(end, 1), round(end - float(np.median(Q[:h])), 1), q.endswith("?")))
    return r, med


def passes(r, max_s):
    if not r["words"] or r["spoken"] > max_s:
        return False
    # a statement must land below where it started; a real question may rise, so only its drift counts
    return all(e is None or (e[0] <= FALLS or e[2]) and (e[1] <= RISES or e[2]) for e in r["ends"])


def why(r, max_s, sents):
    """Why a take failed, naming the sentence at fault."""
    if not r["words"]:
        return "words: heard " + r["heard"]
    if r["spoken"] > max_s:
        return "too long: %.2fs over %.2fs" % (r["spoken"], max_s)
    flat = [s.strip() for s, e in zip(sents, r["ends"]) if e and not e[2] and e[0] > FALLS]
    return ("ends flat or rising: " + ", ".join(flat)) if flat else "no measurable ending"


def misses(r):
    return 99 if not r["words"] else sum(1 for e in r["ends"] if e and not e[2] and e[0] > FALLS)


def main():
    p = argparse.ArgumentParser(usage=__doc__)
    p.add_argument("spec"); p.add_argument("takes"); p.add_argument("--model", default="small.en")
    p.add_argument("--report")
    a = p.parse_args()
    spec = json.load(open(a.spec))
    model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=os.cpu_count())
    failing, best = [], {}
    for line in spec["lines"]:
        sents = [s.strip() for s in re.findall(r"[^.?]+[.?]", line["text"])]
        rows = []
        for f in sorted(glob.glob(os.path.join(a.takes, f"{line['id']}-s*.wav"))):
            r, med = score_take(f, sents, model)
            r["ok"] = passes(r, line["max_s"]); r["median_hz"] = round(med)
            rows.append(r)
            print("%-8s %3dHz %-6s %-5s ends %-26s %s" % (
                r["file"][:-4], r["median_hz"], "%.2fs" % r["spoken"], "fits" if r["spoken"] <= line["max_s"] else "LONG",
                " ".join("?" if e is None else "%+.1f/%+.1f%s" % (e[0], e[1], "?" if e[2] else "")
                         for e in r["ends"]) or "-",
                "PASS" if r["ok"] else ""), flush=True)
        good = [r for r in rows if r["ok"]]
        # among the takes that pass, prefer the most conclusive endings, then the shortest
        pick = min(good or rows, key=lambda r: (sum(e[0] for e in r["ends"] if e and not e[2]), r["spoken"])) if rows else None
        if not rows:
            print("%-8s no takes in %s" % (line["id"], a.takes)); failing.append(line["id"])
        elif not good:
            failing.append(line["id"])
            near = min(rows, key=misses)
            print("%-8s FAILS on %s: %s" % (line["id"], near["file"][:-4], why(near, line["max_s"], sents)))
        else:
            best[line["id"]] = pick["file"]
            print("%-8s best %s" % (line["id"], pick["file"]))
    summary = ["## best: " + " ".join("%s=%s" % kv for kv in best.items()),
               "## failing: " + (" ".join(failing) if failing else "none")]
    for s in summary:
        print(s, flush=True)
    if a.report:
        Path(a.report).write_text("\n".join(summary) + "\n")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())