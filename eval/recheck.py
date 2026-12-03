"""Compare an offline recogniser with the agent on saved synthetic dev audio."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Protocol

import httpx
import soundfile as sf

from eval.analyze import Run, load_runs
from eval.digits import number_spoken
from eval.scenarios import OPERATOR_VOICES, SELLER_VOICES_F, SELLER_VOICES_M
from saakshi.fmt import split_weight

SARVAM_MODEL = "saaras:v4"
GEMINI_MODEL = "gemini-3.5-transcribe"
SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_CHUNK_SECONDS = 25
CAUTION = (
    "The recogniser's own errors are not measured. This check compares a second transcript with the agent's first "
    "proposal; it does not establish which system is correct when they disagree. The saved input WAV spans the full "
    "simulated conversation, so a number's presence does not prove it was heard in the initial statement. Field matching "
    "checks expected number presence, not unit association or utterance position."
)
FIELDS = (
    ("total_kg", "Weight (kg)"),
    ("moisture_pct", "Moisture (%)"),
    ("rate_per_quintal", "Rate (Rs/quintal)"),
)
FIELD_LABELS = dict(FIELDS)
CATEGORIES = {
    "both": "heard right by both",
    "recogniser_only": "recogniser heard it, agent did not",
    "neither": "neither heard it",
    "agent_only": "only the agent heard it",
}
class Transcriber(Protocol):
    model: str

    def transcribe(self, audio_path: Path) -> str: ...


class SarvamTranscriber:
    recogniser = "sarvam"
    model = SARVAM_MODEL

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        if not api_key.strip():
            raise ValueError("SARVAM_API_KEY is required.")
        self.api_key = api_key
        self.client = client if client is not None else httpx.Client(timeout=120)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def transcribe(self, audio_path: Path) -> str:
        audio, sample_rate = sf.read(audio_path, dtype="float32", always_2d=True)
        transcripts = []
        samples_per_chunk = SARVAM_CHUNK_SECONDS * sample_rate
        for start in range(0, len(audio), samples_per_chunk):
            output = io.BytesIO()
            sf.write(
                output,
                audio[start:start + samples_per_chunk],
                sample_rate,
                format="WAV",
                subtype="PCM_16",
            )
            response = self.client.post(
                SARVAM_URL,
                headers={"api-subscription-key": self.api_key},
                data={"model": SARVAM_MODEL, "mode": "transcribe"},
                files={"file": (audio_path.name, output.getvalue(), "audio/wav")},
            )
            response.raise_for_status()
            payload = response.json()
            transcript = payload.get("transcript") if isinstance(payload, dict) else None
            if not isinstance(transcript, str):
                raise ValueError("Sarvam response did not contain a transcript string.")
            if transcript.strip():
                transcripts.append(transcript.strip())
        return " ".join(transcripts)


class GeminiTranscriber:
    recogniser = "gemini"
    model = GEMINI_MODEL

    def __init__(self, api_key: str, client: Any = None) -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY is required.")
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        self.client = client

    def transcribe(self, audio_path: Path) -> str:
        uploaded = self.client.files.upload(file=audio_path)
        try:
            response = self.client.interactions.create(
                model=GEMINI_MODEL,
                input=[uploaded],
            )
            transcript = response.output_text
            if not isinstance(transcript, str):
                raise ValueError("Gemini response did not contain transcript text.")
            return transcript
        finally:
            self.client.files.delete(name=uploaded.name)


def _decimal(value: Any, context: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{context} is not a numeric value.")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{context} is not a numeric value.") from exc
    if not result.is_finite():
        raise ValueError(f"{context} is not a finite numeric value.")
    return result


def _classify(recogniser_heard: bool, agent_correct: bool) -> str:
    if recogniser_heard and agent_correct:
        return "both"
    if recogniser_heard:
        return "recogniser_only"
    if agent_correct:
        return "agent_only"
    return "neither"


def _recogniser_heard_truth(transcript: str, truth: Decimal, field: str) -> bool:
    if not transcript.strip():
        return False
    expected = [truth]
    if field == "total_kg":
        quintals, kilos = split_weight(truth)
        expected = []
        if quintals:
            expected.append(quintals)
        if kilos or not quintals:
            expected.append(kilos)
    return all(number_spoken(transcript, value) for value in expected)


def classify_field(transcript: str, truth: Any, first_proposal: Any, field: str) -> dict[str, Any]:
    truth_value = _decimal(truth, f"truth.{field}")
    if first_proposal is None:
        return {
            "category": None,
            "category_code": None,
            "recogniser_heard_truth": _recogniser_heard_truth(transcript, truth_value, field),
            "agent_correct": None,
            "truth": str(truth_value),
            "first_proposal": None,
        }
    proposal_value = _decimal(first_proposal, f"first_proposal.{field}")
    recogniser_heard = _recogniser_heard_truth(transcript, truth_value, field)
    agent_correct = proposal_value == truth_value
    category = _classify(recogniser_heard, agent_correct)
    return {
        "category": CATEGORIES[category],
        "category_code": category,
        "recogniser_heard_truth": recogniser_heard,
        "agent_correct": agent_correct,
        "truth": str(truth_value),
        "first_proposal": str(proposal_value),
    }


def _manifest_path(runs_path: Path) -> Path:
    appended = Path(f"{runs_path}.manifest.json")
    legacy = runs_path.with_suffix(".manifest.json")
    for candidate in (appended, legacy):
        if candidate.is_file():
            return candidate
    raise ValueError(f"Runner manifest not found beside {runs_path}.")


def _validate_manifest(manifest: Any, runs_path: Path, audio_dir: Path) -> None:
    if not isinstance(manifest, dict):
        raise ValueError("Runner manifest must be a JSON object.")
    args = manifest.get("args")
    tts = manifest.get("tts")
    if not isinstance(args, dict) or args.get("split") != "dev":
        raise ValueError("Only a runner manifest for the dev split is allowed.")
    output_path = args.get("out")
    if not isinstance(output_path, str) or Path(output_path).resolve() != runs_path.resolve():
        raise ValueError("Runner manifest does not match the supplied run file.")
    saved_audio = args.get("save_audio")
    if not isinstance(saved_audio, str) or not saved_audio.strip():
        raise ValueError("The runner manifest does not confirm that audio was saved.")
    if Path(saved_audio).resolve() != audio_dir.resolve():
        raise ValueError("The supplied audio directory does not match the runner manifest.")
    if manifest.get("plumbing_only") is not False:
        raise ValueError("Refusing plumbing-only audio; a real synthetic TTS and Live dev run is required.")
    if (
        not isinstance(tts, dict)
        or tts.get("offline_stand_in") is not False
        or not isinstance(tts.get("model"), str)
        or not tts["model"].strip()
    ):
        raise ValueError("Refusing audio without the runner's synthetic TTS provenance.")


def _validate_run(run: Run) -> None:
    if run.split != "dev":
        raise ValueError(f"Refusing non-dev run {run.scenario_id}.")
    if run.synthetic_fallback:
        raise ValueError(f"Refusing plumbing-only run {run.scenario_id}.")
    if run.operator_voice not in OPERATOR_VOICES or run.seller_voice not in (SELLER_VOICES_M + SELLER_VOICES_F):
        raise ValueError(f"Run {run.scenario_id} is missing the runner's synthetic voice identifiers.")
    if not isinstance(run.meta, dict) or not isinstance(run.meta.get("transcript"), list):
        raise ValueError(f"Run {run.scenario_id} is missing runner transcript metadata.")
    level = run.meta.get("config_level")
    if not isinstance(level, int) or isinstance(level, bool) or level < 0:
        raise ValueError(f"Run {run.scenario_id} is missing a valid Live config level.")


def _audio_path(audio_dir: Path, run: Run) -> Path:
    name = f"{run.scenario_id}_{run.protocol}_in.wav"
    root = audio_dir.resolve()
    path = (root / name).resolve()
    if path.parent != root:
        raise ValueError(f"Invalid audio filename for run {run.scenario_id}.")
    if not path.is_file():
        raise ValueError(f"Saved synthetic input audio is missing for run {run.scenario_id}: {path}")
    try:
        info = sf.info(path)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Saved input audio is not a readable audio file for run {run.scenario_id}.") from exc
    if info.frames <= 0 or info.samplerate <= 0:
        raise ValueError(f"Saved input audio is empty or invalid for run {run.scenario_id}.")
    return path


def _load_inputs(audio_dir: Path, runs_path: Path) -> tuple[list[tuple[Run, Path]], Path, Path]:
    manifest_path = _manifest_path(runs_path)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        runs = load_runs(runs_path)
    except (OSError, json.JSONDecodeError, TypeError) as exc:
        raise ValueError(f"Could not read runner inputs: {exc}") from exc
    _validate_manifest(manifest, runs_path, audio_dir)
    if not runs:
        raise ValueError("The run file contains no runs to cross-check.")
    seen: set[tuple[str, str]] = set()
    validated_runs = []
    for run in runs:
        key = (run.scenario_id, run.protocol)
        if key in seen:
            raise ValueError(f"Duplicate saved-audio run: {run.scenario_id}/{run.protocol}.")
        seen.add(key)
        _validate_run(run)
        validated_runs.append((run, _audio_path(audio_dir, run)))
    return validated_runs, manifest_path, Path(audio_dir).resolve()


def _result_for_run(run: Run, audio_path: Path, transcriber: Transcriber) -> dict[str, Any]:
    transcript = transcriber.transcribe(audio_path)
    if not isinstance(transcript, str):
        raise ValueError(f"Recognizer returned non-text output for run {run.scenario_id}.")
    fields = {}
    for name, label in FIELDS:
        truth = run.truth.get(name)
        proposal = run.first_proposal.get(name) if isinstance(run.first_proposal, dict) else None
        fields[name] = {
            "label": label,
            **classify_field(transcript, truth, proposal, name),
        }
    return {
        "scenario_id": run.scenario_id,
        "protocol": run.protocol,
        "language": run.language,
        "noise": run.noise,
        "audio": str(audio_path),
        "transcript": transcript,
        "transcript_missing": not bool(transcript.strip()),
        "fields": fields,
    }


def _summary(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], Counter[str]] = {}
    for result in results:
        for field, details in result["fields"].items():
            key = (result["language"], result["noise"], field)
            counts = grouped.setdefault(key, Counter())
            category = details["category_code"] or "unscored"
            counts[category] += 1
    return [
        {
            "language": language,
            "noise": noise,
            "field": field,
            "field_label": FIELD_LABELS[field],
            "counts": {key: counts.get(key, 0) for key in (*CATEGORIES, "unscored")},
        }
        for (language, noise, field), counts in sorted(grouped.items())
    ]


def build_report(
    *,
    audio_dir: str | Path,
    runs_path: str | Path,
    transcriber: Transcriber,
) -> dict[str, Any]:
    runs, manifest_path, resolved_audio_dir = _load_inputs(Path(audio_dir), Path(runs_path))
    results = [
        _result_for_run(run, audio_path, transcriber)
        for run, audio_path in runs
    ]
    return {
        "recogniser": getattr(transcriber, "recogniser", transcriber.__class__.__name__),
        "model": transcriber.model,
        "runs_file": str(Path(runs_path)),
        "manifest_file": str(manifest_path),
        "audio_dir": str(resolved_audio_dir),
        "caution": CAUTION,
        "runs": results,
        "summary": _summary(results),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Offline second-recogniser cross-check",
        "",
        f"> **Caution:** {report['caution']}",
        "",
        f"Recogniser: {report['recogniser']} · model/version: `{report['model']}`.",
        f"Runs: `{report['runs_file']}` · manifest: `{report['manifest_file']}` · audio: `{report['audio_dir']}`.",
        f"Transcribed runs: {sum(not run['transcript_missing'] for run in report['runs'])}; "
        f"empty transcripts: {sum(run['transcript_missing'] for run in report['runs'])}.",
        "",
        "| Language | Noise | Field | Heard right by both | Recogniser heard it, agent did not | Neither heard it | Only agent heard it | Unscored |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in report["summary"]:
        counts = row["counts"]
        lines.append(
            "| " + " | ".join(str(value) for value in (
                row["language"], row["noise"], row["field_label"],
                counts["both"], counts["recogniser_only"], counts["neither"],
                counts["agent_only"], counts["unscored"],
            )) + " |"
        )
    lines.extend(["", CAUTION, ""])
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Paid opt-in: SARVAM_API_KEY for --recogniser sarvam; GEMINI_API_KEY for --recogniser gemini. "
            "The key value is never printed. No call is made unless the key and explicit paid-API flag are present."
        ),
    )
    parser.add_argument("--audio-dir", required=True, help="directory written by eval.runner --save-audio")
    parser.add_argument("--runs", required=True, help="dev JSONL written by eval.runner")
    parser.add_argument("--recogniser", required=True, choices=("sarvam", "gemini"))
    parser.add_argument("--out", required=True, help="Markdown report path")
    parser.add_argument("--json", dest="json_out", required=True, help="JSON report path")
    parser.add_argument(
        "--i-know-this-calls-a-paid-api",
        action="store_true",
        help="required explicit consent before any recognizer network call",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.i_know_this_calls_a_paid_api:
        print("ERROR: refusing paid transcription without --i-know-this-calls-a-paid-api.", file=sys.stderr)
        return 2
    key_name = "SARVAM_API_KEY" if args.recogniser == "sarvam" else "GEMINI_API_KEY"
    api_key = os.environ.get(key_name, "").strip()
    if not api_key:
        print(f"ERROR: {key_name} is required; its value is never printed.", file=sys.stderr)
        return 2

    transcriber: Transcriber
    if args.recogniser == "sarvam":
        transcriber = SarvamTranscriber(api_key)
    else:
        transcriber = GeminiTranscriber(api_key)
    try:
        report = build_report(audio_dir=args.audio_dir, runs_path=args.runs, transcriber=transcriber)
        markdown_path, json_path = Path(args.out), Path(args.json_out)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(render_markdown(report), encoding="utf-8")
        json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, httpx.HTTPError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        close = getattr(transcriber, "close", None)
        if callable(close):
            close()
    print(f"Wrote {markdown_path} and {json_path} using {report['model']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
