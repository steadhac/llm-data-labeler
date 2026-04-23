"""
llm-data-labeler
----------------
Classify text samples against a guidelines document using an LLM.

Usage:
    python main.py                                    # default sample + guidelines
    python main.py --samples samples/example.csv
    python main.py --guidelines guidelines/content_policy.txt
    python main.py --samples samples/example.csv --save
"""

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich import box

from labeler import MODEL, PROVIDER, build_client, classify_sample, load_guidelines, load_prompt_template

load_dotenv()
console = Console()

RATE_LIMIT_DELAY = 0.3
REQUIRED_CSV_COLUMNS = {"id", "text"}

LABEL_COLORS = {
    "APPROVED": "green",
    "NEEDS_REVIEW": "yellow",
    "REJECTED": "red",
    "ERROR": "bright_red",
}

CONFIDENCE_COLORS = {
    "HIGH": "cyan",
    "MEDIUM": "yellow",
    "LOW": "orange3",
}


def load_samples(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run(samples_path: str, guidelines_path: str, save: bool):
    console.print("\n[bold]LLM Data Labeler[/bold]", style="bold blue")
    console.print(f"  Guidelines : {guidelines_path}")
    console.print(f"  Samples    : {samples_path}")
    console.print(f"  Provider   : {PROVIDER}")
    console.print(f"  Model      : {MODEL}\n")

    client = build_client()
    template = load_prompt_template()
    guidelines = load_guidelines(guidelines_path)
    samples = load_samples(samples_path)

    if samples and not REQUIRED_CSV_COLUMNS.issubset(samples[0].keys()):
        console.print(f"[red]CSV must contain columns: {REQUIRED_CSV_COLUMNS}[/red]")
        sys.exit(1)

    results = []
    table = Table(box=box.SIMPLE_HEAD, show_lines=False, expand=True)
    table.add_column("ID", style="dim", width=8)
    table.add_column("Topic", width=10)
    table.add_column("Label", width=12)
    table.add_column("Confidence", width=11)
    table.add_column("Rules", width=12)
    table.add_column("Reasoning", ratio=1, no_wrap=False)

    with console.status("[bold green]Classifying samples…") as status:
        for i, sample in enumerate(samples):
            status.update(f"[bold green]Classifying {i+1}/{len(samples)}: {sample['id']}")
            result = classify_sample(
                client, template, guidelines,
                topic=sample.get("topic", "general"),
                text=sample.get("text", ""),
            )
            result["id"] = sample["id"]
            result["topic"] = sample.get("topic", "")
            result["original_text"] = sample.get("text", "")
            results.append(result)

            label = result.get("label", "ERROR")
            conf = result.get("confidence", "LOW")
            rules = ", ".join(result.get("rules_triggered", [])) or "—"
            reasoning = result.get("reasoning", "")

            table.add_row(
                sample["id"],
                sample.get("topic", ""),
                f"[{LABEL_COLORS.get(label, 'white')}]{label}[/]",
                f"[{CONFIDENCE_COLORS.get(conf, 'white')}]{conf}[/]",
                rules,
                reasoning,
            )
            time.sleep(RATE_LIMIT_DELAY)

    console.print(table)

    # Summary stats
    label_counts = {}
    for r in results:
        label_counts[r.get("label", "ERROR")] = label_counts.get(r.get("label", "ERROR"), 0) + 1

    console.print("\n[bold]Summary[/bold]")
    for label, count in sorted(label_counts.items()):
        color = LABEL_COLORS.get(label, "white")
        console.print(f"  [{color}]{label}[/] : {count}/{len(results)}")

    if save:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = Path("results") / f"labels_{ts}.json"
        out_path.parent.mkdir(exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(results, f, indent=2)
        console.print(f"\n[dim]Results saved to {out_path}[/dim]")


def main():
    parser = argparse.ArgumentParser(description="Classify text samples with an LLM.")
    parser.add_argument(
        "--samples",
        default="samples/example.csv",
        help="Path to CSV file with columns: id, topic, text",
    )
    parser.add_argument(
        "--guidelines",
        default="guidelines/content_policy.txt",
        help="Path to guidelines text file",
    )
    parser.add_argument("--save", action="store_true", help="Save results to results/")
    args = parser.parse_args()

    if not Path(args.samples).exists():
        console.print(f"[red]Samples file not found: {args.samples}[/red]")
        sys.exit(1)
    if not Path(args.guidelines).exists():
        console.print(f"[red]Guidelines file not found: {args.guidelines}[/red]")
        sys.exit(1)

    run(args.samples, args.guidelines, args.save)


if __name__ == "__main__":
    main()
