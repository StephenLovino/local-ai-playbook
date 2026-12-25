#!/usr/bin/env python3
"""Generate every line of a script, check the takes, and regenerate only the failures.

  pipeline.py <spec.json> --name X [--takes 4] [--rounds 3] [--seed 1] [--keep-llm]

The first round generates every line; each later round regenerates only the
lines whose takes all failed, with a fresh block of seeds, so a bad line never costs a reload. The
voice step goes through gpu-run, which unloads the LLM first unless you pass --keep-llm.

Rewording a line that keeps failing stays with you: a reword is a writing decision
rather than a generation one, and every model swap costs a load. The report at the end names the
lines that failed and why, so you know what to ask the LLM for.
Exit 0 when every line passes, 1 when some line still fails after --rounds.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = HERE / ".venv/bin/python"            # VoxCPM2, torch pinned to 2.11.0
CHECKS = HERE / ".venv-checks/bin/python"  # faster-whisper, kept separate from the above


def main():
    p = argparse.ArgumentParser(usage=__doc__)
    p.add_argument("spec"); p.add_argument("--name", default="narration")
    p.add_argument("--takes", type=int, default=4); p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--seed", type=int, default=1); p.add_argument("--keep-llm", action="store_true")
    p.add_argument("--model", default="small.en")
    a = p.parse_args()

    spec = json.loads(Path(a.spec).read_text())
    out = HERE / "out" / a.name
    out.mkdir(parents=True, exist_ok=True)
    for tool in (PY, CHECKS, HERE / "gpu-run"):
        if not tool.exists():
            sys.exit(f"pipeline: {tool} is missing; see \"Voice\" in README.md")

    failing = [l["id"] for l in spec["lines"]]
    for r in range(1, a.rounds + 1):
        seed = a.seed + (r - 1) * a.takes
        todo = [l for l in spec["lines"] if l["id"] in failing] if r > 1 else spec["lines"]
        if r > 1 and not todo:
            break
        # narrate.py reads ref, prompt and prompt_text from the spec, so a partial spec still clones
        specfile = Path(a.spec) if r == 1 else out / f".spec-r{r}.json"
        if r > 1:
            specfile.write_text(json.dumps(dict(spec, lines=todo)))
        gpu = [str(HERE / "gpu-run")] + ([] if a.keep_llm else ["--evict"]) + ["--",
               str(PY), str(HERE / "narrate.py"), str(specfile), str(out),
               "--takes", str(a.takes), "--seed", str(seed)]
        print(f"\n=== round {r}/{a.rounds}: {len(todo)} line(s), seeds {seed}-{seed + a.takes - 1}", flush=True)
        code = subprocess.run(gpu).returncode
        if code:
            sys.exit(f"pipeline: generation exited {code}" +
                     (" (a model is loaded; rerun without --keep-llm)" if code == 3 else ""))
        report = out / f".report-r{r}.txt"
        subprocess.run([str(CHECKS), str(HERE / "score.py"), str(specfile), str(out),
                        "--model", a.model, "--report", str(report)])
        # a round only rechecks the lines still failing, so this list only ever shrinks. The report
        # says "none" when nothing failed, so keep only real line ids.
        ids = set(report.read_text().split("## failing: ")[-1].split("\n")[0].split())
        failing = [l["id"] for l in spec["lines"] if l["id"] in ids]
    print("\n=== report")
    if failing:
        print(f"still failing after {a.rounds} round(s): " + " ".join(failing))
        print("ask the LLM to reword those, then rerun. A line failing on words alone is worth"
              " --model medium.en: small models mishear the first word of a clip.")
    else:
        print(f"every line passed; the takes it picked are in {out}, named per round.")
        print("listen to them before using one: numbers do not show whether a voice sounds natural.")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
