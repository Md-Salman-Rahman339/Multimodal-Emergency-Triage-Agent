"""Reproducible offline evaluation runner for Member 2 metrics.

Modes:
1. Extraction evaluation on a synthetic scenario split (default: ``dev``).
2. WER evaluation on the audio manifest using a hypotheses JSON mapping, or
   optionally by transcribing clips with the real faster-whisper adapter.

Examples:
    python scripts/run_evaluation.py --split dev
    python scripts/run_evaluation.py --manifest data/audio/manifest.jsonl \
        --hypotheses hypotheses.json --out experiments/m2_wer.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from triage.core.models import PatientFields
from triage.evaluation import (
    ClipWerResult,
    WerAggregate,
    evaluate_manifest,
    extraction_report,
)
from triage.nlp import RegexExtractor
from triage.speech import FasterWhisperAdapter

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIOS_DIR = REPO_ROOT / "data" / "scenarios"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "audio" / "manifest.jsonl"
SPLITS = ("dev", "validation", "test")
_LANGUAGE_TO_WHISPER = {"bangla": "bn", "banglish": "bn", "english": "en"}


def load_scenario_split(
    split: str = "dev", *, scenarios_dir: Path = DEFAULT_SCENARIOS_DIR
) -> list[dict[str, Any]]:
    """Load one scenario JSONL split."""
    if split not in SPLITS:
        raise ValueError(f"split must be one of {SPLITS}, got {split!r}")
    path = scenarios_dir / "text" / f"{split}.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"Scenario split not found: {path}")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def gold_to_patient_fields(gold: Mapping[str, Any]) -> PatientFields:
    """Convert a scenario gold label object into a validated PatientFields."""
    return PatientFields.model_validate(dict(gold))


def evaluate_extraction_split(
    split: str = "dev",
    *,
    scenarios_dir: Path = DEFAULT_SCENARIOS_DIR,
    extractor: Any | None = None,
) -> dict[str, Any]:
    """Evaluate a deterministic extractor against gold labels for one split."""
    records = load_scenario_split(split, scenarios_dir=scenarios_dir)
    active_extractor = extractor or RegexExtractor()
    gold: list[PatientFields] = []
    predictions: list[PatientFields] = []
    per_example_errors: list[dict[str, Any]] = []
    for record in records:
        gold_fields = gold_to_patient_fields(record["gold"])
        result = active_extractor.extract(str(record["text"]))
        gold.append(gold_fields)
        predictions.append(result.fields)
        if result.errors:
            per_example_errors.append(
                {
                    "scenario_id": record["scenario_id"],
                    "errors": list(result.errors),
                }
            )
    metrics = extraction_report(gold, predictions)
    return {
        "mode": "extraction",
        "config": {
            "split": split,
            "n": len(records),
            "extractor": type(active_extractor).__name__,
            "synthetic": True,
        },
        "metrics": metrics,
        "extraction_error_examples": per_example_errors[:20],
    }


def _wer_report_to_dict(report: Mapping[str, Any]) -> dict[str, Any]:
    overall = report["overall"]
    by_language = report["by_language"]
    by_condition = report["by_condition"]
    clips = report["clips"]
    assert isinstance(overall, WerAggregate)
    return {
        "overall": asdict(overall),
        "by_language": {
            str(name): asdict(value) for name, value in by_language.items()
        },
        "by_condition": {
            str(name): asdict(value) for name, value in by_condition.items()
        },
        "clips": [asdict(item) for item in clips if isinstance(item, ClipWerResult)],
    }


def evaluate_wer_hypotheses(
    manifest_path: Path,
    hypotheses: Mapping[str, str],
) -> dict[str, Any]:
    """Evaluate WER against manifest gold transcripts and audio_id hypotheses."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Audio manifest not found: {manifest_path}")
    records = [
        json.loads(line)
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate_manifest(records, hypotheses)
    return {
        "mode": "wer",
        "config": {"manifest": manifest_path.as_posix(), "n": len(records)},
        "metrics": _wer_report_to_dict(report),
        "offline": True,
        "note": (
            "WER on synthetic formant fixtures tests plumbing/formatting only; "
            "it is not evidence of real Bangla ASR accuracy."
        ),
    }


def transcribe_manifest(
    manifest_path: Path, *, model_size: str = "small"
) -> dict[str, str]:
    """Optionally transcribe manifest clips with the real faster-whisper adapter."""
    manifest_dir = manifest_path.parent
    records = [
        json.loads(line)
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    adapter = FasterWhisperAdapter(model_size=model_size)
    hypotheses: dict[str, str] = {}
    for record in records:
        audio_path = manifest_dir / str(record["file"])
        language = _LANGUAGE_TO_WHISPER.get(str(record.get("language", "")), "bn")
        result = adapter.transcribe(str(audio_path), language=language)
        hypotheses[str(record["audio_id"])] = result.text
    return hypotheses


def run(args: argparse.Namespace) -> dict[str, Any]:
    if getattr(args, "system", False):
        from triage.config.settings import Settings
        from triage.evaluation.system_runner import run_system_evaluation

        return run_system_evaluation(
            Settings(),
            split=args.split,
            run_id=args.run_id,
            output_root=args.experiments_dir,
            latency_sample_size=args.latency_sample_size,
        )
    if args.manifest is not None:
        if args.transcribe_model:
            hypotheses = transcribe_manifest(
                args.manifest, model_size=args.transcribe_model
            )
        elif args.hypotheses is not None:
            loaded: Any = json.loads(args.hypotheses.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("hypotheses file must contain a JSON object.")
            hypotheses = {str(k): str(v) for k, v in loaded.items()}
        else:
            raise ValueError("WER mode requires --hypotheses or --transcribe-model.")
        result = evaluate_wer_hypotheses(args.manifest, hypotheses)
        if args.transcribe_model:
            result["config"]["model_size"] = args.transcribe_model
            result["offline"] = False
        return result
    return evaluate_extraction_split(args.split)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Member 2 extraction or WER evaluation."
    )
    parser.add_argument("--split", choices=SPLITS, default="dev")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--hypotheses", type=Path, default=None)
    parser.add_argument("--transcribe-model", default=None)
    parser.add_argument(
        "--system",
        action="store_true",
        help=(
            "Run the offline system evaluation (extraction, retrieval, routing, "
            "latency/safety) and write experiments/<run_id>/metrics.json"
        ),
    )
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--experiments-dir", type=Path, default=Path("experiments"))
    parser.add_argument("--latency-sample-size", type=int, default=10)
    parser.add_argument("--out", type=Path, default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
