"""Run the shuffled-grade ablation with a privately supplied grade file.

Requires a local Ollama server. No inventory or reference labels are bundled.
"""
import argparse
import collections
import json
import random
import urllib.request
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED = 20261231
OPTIONS = {"num_ctx": 4096, "num_predict": 64, "temperature": 0, "seed": 42}
SCHEMA = {"type": "object", "properties": {"choice": {"type": "string",
          "enum": ["A", "B", "T"]}}, "required": ["choice"],
          "additionalProperties": False}
PREFIX = ("以中文为第二语言的学习者为对象，比较以下两段古诗词在汉字识读方面的难度。"
          "请考虑生僻或不熟悉的字、古汉语用字、古今义差异、难字集中程度及不常见的字形。"
          "不要根据文学价值、背诵熟悉度或作者知名度判断。"
          "另附按原文顺序逐字对应的字表等级。A、B、C、D、E依次由易到难。OOV表示字表未收录。")
SUFFIX = ('\nA更难选A，B更难选B，难度相当选T。只返回JSON，例如 '
          '{"choice":"A"}、{"choice":"B"} 或 {"choice":"T"}。')


def make_mapping(grades):
    rng = random.Random(SEED)
    ordered = []
    for grade in "ABCDE":
        group = [c for c in sorted(grades) if grades[c] == grade]
        rng.shuffle(group)
        ordered.extend(group)
    labels = [grades[c] for c in ordered]
    if not labels:
        raise ValueError("No non-OOV grades")
    largest = max(collections.Counter(labels).values())
    shifts = list(range(largest + 1, len(ordered) - largest))
    if not shifts:
        raise ValueError("Grade frequencies do not permit the specified rotation")
    shift = rng.choice(shifts)
    mapping = dict(grades)
    for i, char in enumerate(ordered):
        mapping[char] = labels[(i + shift) % len(labels)]
    if any(mapping[c] == grades[c] for c in ordered):
        raise ValueError("Non-OOV fixed point detected")
    if collections.Counter(mapping.values()) != collections.Counter(grades.values()):
        raise ValueError("Grade frequencies changed")
    return mapping, shift


def prompt(poems, mapping, a, b):
    result = PREFIX
    for label, pid in (("A", a), ("B", b)):
        text = poems[pid]
        result += "\n" + label + "\n" + text + "\n逐字等级：" + " ".join(mapping[c] for c in text)
    return result + SUFFIX


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grades", required=True, type=Path,
                        help="Private JSON object mapping each input character to A-E or OOV")
    parser.add_argument("--model", required=True, help="Local Ollama model tag")
    parser.add_argument("--stage", choices=["pilot", "formal"], default="pilot")
    parser.add_argument("--output", required=True, type=Path,
                        help="Private output directory outside the repository")
    args = parser.parse_args()
    out = args.output.resolve()
    repo = ROOT.parents[1]
    if out == repo or repo in out.parents:
        parser.error("Choose an output directory outside the repository")
    data = json.loads((ROOT / "poems.json").read_text(encoding="utf-8"))
    poems = {p["poem_id"]: p["text"] for p in data["poems"]}
    used = set("".join(poems.values()))
    supplied = json.loads(args.grades.read_text(encoding="utf-8"))
    if not used <= supplied.keys() or any(supplied[c] not in ("A", "B", "C", "D", "E", "OOV") for c in used):
        parser.error("Provide a valid grade or explicit OOV for every input character")
    grades = {c: supplied[c] for c in used}
    mapping, shift = make_mapping(grades)
    pairs = list(combinations(poems, 2))
    if len(pairs) != 136:
        raise ValueError("Expected 136 unordered pairs")
    if args.stage == "pilot":
        pairs = pairs[:6]
    jobs = pairs + [(b, a) for a, b in pairs]
    random.Random(42).shuffle(jobs)
    out.mkdir(parents=True, exist_ok=True)
    path = out / (args.stage + "_answers.json")
    # Start a fresh run in a new directory to avoid mixing models or configurations.
    if path.exists():
        raise ValueError("Output already exists; use a fresh directory")
    answers = []
    for a, b in jobs:
        req = {"model": args.model, "messages": [{"role": "user", "content": prompt(poems, mapping, a, b)}],
               "format": SCHEMA, "stream": False, "options": OPTIONS}
        if args.model.startswith(("qwen3:", "qwen3.5:")):
            req["think"] = False
        request = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                  data=json.dumps(req, ensure_ascii=False).encode("utf-8"),
                  headers={"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=300) as response:
            result = json.load(response)
        raw = result.get("message", {}).get("content", "")
        try:
            choice = json.loads(raw).get("choice")
        except (ValueError, AttributeError):
            choice = None
        if choice not in ("A", "B", "T"):
            choice = None
        answers.append({"model": args.model, "poem_a": a, "poem_b": b, "choice": choice})
        write_json(path, {"stage": args.stage, "shuffle_seed": SEED, "rotation": shift,
                         "options": OPTIONS, "answers": answers})
        print(f"{len(answers)}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
