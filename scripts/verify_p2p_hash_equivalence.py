import argparse
import json
from pathlib import Path

CHECKPOINTS = ("1", "10", "50", "100")


def load_summary(path, label):
    summary = json.loads(Path(path).read_text(encoding="utf-8"))
    runs = summary.get("runs")
    if not isinstance(runs, list) or len(runs) != 5:
        raise AssertionError(f"{label}: cinq répétitions sont obligatoires.")
    for index, run in enumerate(runs, 1):
        hashes = run.get("intermediate_state_sha256")
        if not isinstance(hashes, dict) or set(hashes) != set(CHECKPOINTS):
            raise AssertionError(
                f"{label} run {index}: hashes intermédiaires incomplets."
            )
        if run.get("state_sha256") != hashes["100"]:
            raise AssertionError(
                f"{label} run {index}: hash final différent du tick 100."
            )
        if run.get("pytest_exit_code", 0) != 0:
            raise AssertionError(f"{label} run {index}: pytest en échec.")
    aggregate = summary.get("aggregate", {})
    if not aggregate.get("state_hashes_identical"):
        raise AssertionError(f"{label}: hashes finaux instables entre répétitions.")
    if not aggregate.get("intermediate_hashes_identical"):
        raise AssertionError(
            f"{label}: hashes intermédiaires instables entre répétitions."
        )
    return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--optimized", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    baseline = load_summary(args.baseline, "Référence")
    optimized = load_summary(args.optimized, "Optimisé")
    checkpoints = (*CHECKPOINTS, "final")
    for tick in checkpoints:
        baseline_hashes = {
            run["state_sha256"]
            if tick == "final"
            else run["intermediate_state_sha256"][tick]
            for run in baseline
        }
        optimized_hashes = {
            run["state_sha256"]
            if tick == "final"
            else run["intermediate_state_sha256"][tick]
            for run in optimized
        }
        if len(baseline_hashes) != 1 or len(optimized_hashes) != 1:
            raise AssertionError(f"Hash instable au tick {tick}.")
        if baseline_hashes != optimized_hashes:
            raise AssertionError(f"Divergence référence/optimisé au tick {tick}.")

    lines = [
        "# Équivalence déterministe P2P",
        "",
        "Les cinq répétitions de chaque version produisent les mêmes hashes aux checkpoints 1, 10, 50, 100 et à l'état final. Référence et optimisé sont identiques à chaque checkpoint.",
        "",
        "| Version | Run | Tick 1 | Tick 10 | Tick 50 | Tick 100 / final |",
        "|---|---:|---|---|---|---|",
    ]
    for label, runs in (("Référence", baseline), ("Optimisé", optimized)):
        for index, run in enumerate(runs, 1):
            hashes = run["intermediate_state_sha256"]
            lines.append(
                f"| {label} | {index} | {hashes['1']} | {hashes['10']} | "
                f"{hashes['50']} | {hashes['100']} |"
            )
    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
