"""Set up and run a blinded human review of the synthetic pilot."""

import argparse
import csv
import json
import random
import time
from pathlib import Path

from experiments.review.pilot import run_pilot, write_csv, write_json


ARMS = ("log", "region", "spatial")
BUDGET = 20


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def setup(output, seed):
    output.mkdir(parents=True)
    coordinator = output / "coordinator"
    coordinator.mkdir()
    raw = coordinator / "pilot"
    run_pilot(raw, seed, count=900, replicates=3)
    rng = random.Random(seed)
    by_case = {}
    for row in read_csv(raw / "coordinator" / "scoring-key.csv"):
        if row["split"] == "test":
            by_case.setdefault(row["case"], []).append(row["map_id"])

    trials = []
    for case, maps in by_case.items():
        rng.shuffle(maps)
        trials.extend(
            {"map_id": map_id, "case": case, "arm": arm}
            for arm, map_id in zip(ARMS, maps, strict=True)
        )
    rng.shuffle(trials)
    reviewer = output / "reviewer"
    reviewer.mkdir()
    for index, trial in enumerate(trials, start=1):
        trial["trial"] = f"trial-{index:02}"
        packet = reviewer / trial["trial"]
        packet.mkdir()
        source = raw / "analyst" / trial["map_id"]
        runs = read_csv(source / "run-log.csv")
        identifiers = {row["run_id"]: str(i) for i, row in enumerate(runs, start=1)}
        visible = ["sequence", "known_condition", "declared_shared", "joint_error"]
        if trial["arm"] == "region":
            visible.append("region")
            write_csv(packet / "region-table.csv", read_csv(source / "region-table.csv"))
        elif trial["arm"] == "spatial":
            visible.extend(("x", "y"))
            view = json.loads((source / "spatial-view.json").read_text(encoding="utf-8"))
            for card in view["evidence_cards"]:
                card["run_ids"] = [identifiers[run_id] for run_id in card["run_ids"]]
            write_json(packet / "spatial-view.json", view)
        write_csv(packet / "runs.csv", [
            {"record": identifiers[row["run_id"]], **{field: row[field] for field in visible}}
            for row in runs
        ])
    write_json(coordinator / "assignment-key.json", trials)
    print(f"Prepared {len(trials)} trials. Open packets under {reviewer}.")


def review(output, trial_id):
    coordinator = output / "coordinator"
    trials = json.loads((coordinator / "assignment-key.json").read_text(encoding="utf-8"))
    trial = next((trial for trial in trials if trial["trial"] == trial_id), None)
    if trial is None:
        raise SystemExit("Unknown trial. Use a directory name from reviewer/.")
    responses = output / "responses"
    responses.mkdir(exist_ok=True)
    response = responses / f"{trial_id}.json"
    draft = responses / f"{trial_id}.draft"
    if response.exists():
        raise SystemExit("This trial already has a saved response.")
    source_log = coordinator / "pilot" / "analyst" / trial["map_id"] / "source-log.csv"
    records = read_csv(source_log)
    # Neutral IDs conceal case and source names while preserving identity across checks.
    aliases = {}
    for record in records:
        for field in ("source_a", "source_b"):
            aliases.setdefault(record[field], f"source-{len(aliases) + 1:02}")
    print(f"Open {output / 'reviewer' / trial_id}. You can inspect {BUDGET} distinct source records.")
    print("Enter a record number from runs.csv, or press Enter to finish.")
    inspected = {
        int(index): evidence
        for index, evidence in json.loads(draft.read_text(encoding="utf-8")).items()
    } if draft.exists() else {}
    while len(inspected) < BUDGET:
        value = input(f"[{len(inspected)}/{BUDGET}] Record: ").strip()
        if not value:
            break
        if not value.isdecimal() or not 1 <= int(value) <= len(records):
            print("Use a record number from the packet.")
            continue
        index = int(value)
        record = records[index - 1]
        evidence = {field: aliases[record[field]] for field in ("source_a", "source_b")}
        inspected[index] = evidence
        checkpoint = draft.with_suffix(".tmp")
        write_json(checkpoint, inspected)
        for attempt in range(5):
            try:
                checkpoint.replace(draft)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.05 * (attempt + 1))
        print(f"Record {index} | A: {evidence['source_a']} | B: {evidence['source_b']}")
    answer = input("Decision [verified / no new dependency / not verified]: ").strip()
    while answer not in ("verified", "no new dependency", "not verified") or (
        answer == "verified" and not inspected
    ):
        answer = input("Choose a listed decision. Verification requires an inspected record: ").strip()
    citation = None
    if answer == "verified":
        while citation not in inspected:
            value = input("Which inspected record supports your finding? ").strip()
            citation = int(value) if value.isascii() and value.isdecimal() else None
    explanation = input("Evidence and why it changes the control rule, if applicable: ").strip()
    write_json(response, {"trial": trial_id, "inspected": inspected,
                          "decision": answer, "citation": citation, "evidence": explanation})
    draft.unlink(missing_ok=True)
    print(f"Response saved to {response}.")


def score(output):
    coordinator = output / "coordinator"
    trials = json.loads((coordinator / "assignment-key.json").read_text(encoding="utf-8"))
    detail = []
    for trial in trials:
        response = output / "responses" / f"{trial['trial']}.json"
        if not response.exists():
            continue
        result = json.loads(response.read_text(encoding="utf-8"))
        found = result["decision"] == "verified"
        cited = result["inspected"].get(str(result.get("citation")))
        citation_matches = bool(cited and cited["source_a"] == cited["source_b"])
        positive = trial["case"] == "hidden_shared"
        if found and positive and citation_matches:
            outcome = "citation checks out; review reasoning"
        elif found and positive:
            outcome = "unsupported discovery"
        elif found:
            outcome = "false discovery claim"
        elif positive:
            outcome = "missed dependency"
        else:
            outcome = "no false discovery claim"
        detail.append({
            "trial": trial["trial"],
            "arm": trial["arm"],
            "case": trial["case"],
            "records_inspected": len(result["inspected"]),
            "outcome": outcome,
            "explanation": result["evidence"],
        })
    print(f"{len(detail)} of {len(trials)} trials complete.")
    if len(detail) < len(trials):
        print("Scoring opens after all responses are saved.")
        return
    report = coordinator / "review-results.csv"
    write_csv(report, detail)
    print(f"Results saved to {report}. Review the explanations before awarding discovery credit.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("setup")
    create.add_argument("output", type=Path)
    create.add_argument("--seed", type=int, default=2027)
    conduct = commands.add_parser("review")
    conduct.add_argument("output", type=Path)
    conduct.add_argument("trial")
    results = commands.add_parser("score")
    results.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "setup":
        setup(args.output, args.seed)
    elif args.command == "review":
        try:
            review(args.output, args.trial)
        except (EOFError, KeyboardInterrupt):
            print("\nReview paused. Run the same command to resume saved inspections.")
    else:
        score(args.output)


if __name__ == "__main__":
    main()
