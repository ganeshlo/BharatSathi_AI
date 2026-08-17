import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from knowledge.services import retrieve


DEFAULT_CASES = [
    {"question": "Tell me about Atal Pension Yojana", "expected": ["apy"]},
    {"question": "Explain APY", "expected": ["apy"]},
    {"question": "What documents are needed for PMAY?", "expected": ["pmay-u", "pmay-g"]},
    {"question": "Loans for farmers", "expected": ["kcc", "pm-kisan", "pmfby"]},
    {"question": "Health insurance for poor families", "expected": ["ab-pmjay"]},
    {"question": "Show schemes for women entrepreneurs", "expected": ["sui", "us", "pmegp"]},
]


class Command(BaseCommand):
    help = "Evaluate verified-scheme retrieval against a versioned JSON question set."

    def add_arguments(self, parser):
        parser.add_argument("--dataset", help="JSON file containing [{question, expected:[slug,...]}].")
        parser.add_argument("--limit", type=int, default=5)
        parser.add_argument("--fail-under", type=float, default=None, help="Optional minimum recall percentage for CI.")

    def handle(self, *args, **options):
        cases = DEFAULT_CASES
        if options["dataset"]:
            try:
                cases = json.loads(Path(options["dataset"]).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise CommandError(f"Could not read evaluation dataset: {exc}") from exc
        if not isinstance(cases, list) or not cases:
            raise CommandError("Evaluation dataset must be a non-empty JSON list.")
        hits = expected_total = returned_total = 0
        for case in cases:
            question, expected = str(case.get("question", "")).strip(), set(case.get("expected") or [])
            if not question or not expected:
                raise CommandError("Every evaluation case requires question and expected slugs.")
            returned = list(dict.fromkeys(chunk.document.scheme.slug for _, chunk in retrieve(question, limit=options["limit"], language="en")))
            returned_set = set(returned)
            matched = expected & returned_set
            hits += len(matched)
            expected_total += len(expected)
            returned_total += len(returned_set)
            marker = "PASS" if returned_set == expected else ("EXTRA" if matched == expected else "MISS")
            self.stdout.write(f"{marker} | {question} | expected={sorted(expected)} returned={returned}")
        recall = 100 * hits / expected_total
        precision = 100 * hits / max(returned_total, 1)
        self.stdout.write(self.style.SUCCESS(
            f"Retrieval recall: {recall:.1f}% ({hits}/{expected_total}); precision: {precision:.1f}% ({hits}/{returned_total})"
        ))
        if options["fail_under"] is not None and recall < options["fail_under"]:
            raise CommandError(f"Recall {recall:.1f}% is below required {options['fail_under']:.1f}%")
