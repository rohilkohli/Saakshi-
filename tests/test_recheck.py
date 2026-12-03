import json
from decimal import Decimal
from types import SimpleNamespace

import httpx
import numpy as np
import pytest
import soundfile as sf

from eval import recheck
from eval.digits import number_spoken
from saakshi.numwords import number_words

_UNSET = object()


class FakeTranscriber:
    model = "offline-fixture-v1"

    def __init__(self, transcript):
        self.transcript = transcript
        self.calls = []

    def transcribe(self, audio_path):
        self.calls.append(audio_path)
        return self.transcript


def _run(*, first_proposal=_UNSET, synthetic_fallback=False):
    return {
        "scenario_id": "DEV0001",
        "protocol": "closed_loop",
        "split": "dev",
        "language": "hi",
        "noise": "mandi_5db",
        "final_state": "committed",
        "truth": {"total_kg": 2585, "moisture_pct": 12.5, "rate_per_quintal": 2585},
        "first_proposal": (
            {"total_kg": 2585, "moisture_pct": 12.5, "rate_per_quintal": 2585}
            if first_proposal is _UNSET else first_proposal
        ),
        "synthetic_fallback": synthetic_fallback,
        "operator_voice": "Charon",
        "seller_voice": "Puck",
        "meta": {"transcript": [], "config_level": 1},
    }


def _inputs(tmp_path, *, manifest=None, run=None):
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(exist_ok=True)
    audio_path = audio_dir / "DEV0001_closed_loop_in.wav"
    sf.write(audio_path, np.zeros(1600, dtype=np.float32), 16000, subtype="PCM_16")

    runs_path = tmp_path / "dev.jsonl"
    runs_path.write_text(json.dumps(run or _run()) + "\n", encoding="utf-8")
    manifest_path = tmp_path / "dev.jsonl.manifest.json"
    manifest_data = manifest or {
        "args": {"split": "dev", "save_audio": str(audio_dir)},
        "plumbing_only": False,
        "tts": {"offline_stand_in": False, "model": "gemini-2.5-flash-preview-tts"},
    }
    manifest_args = manifest_data.setdefault("args", {})
    manifest_args.setdefault("split", "dev")
    manifest_args.setdefault("save_audio", str(audio_dir))
    manifest_args.setdefault("out", str(runs_path))
    manifest_path.write_text(json.dumps(manifest_data), encoding="utf-8")
    return audio_dir, runs_path, audio_path


@pytest.mark.parametrize(
    ("transcript", "proposal", "expected"),
    [
        ("2585", 2585, "heard right by both"),
        ("2585", 2500, "recogniser heard it, agent did not"),
        ("2500", 2500, "neither heard it"),
        ("2500", 2585, "only the agent heard it"),
    ],
)
def test_classifies_each_comparison_case(transcript, proposal, expected):
    result = recheck.classify_field(transcript, 2585, proposal, "rate_per_quintal")

    assert result["category"] == expected


@pytest.mark.parametrize("language", ["hi", "pa", "en"])
def test_existing_number_parser_recognises_number_words(language):
    spoken = number_words(2585, language)

    assert number_spoken(spoken, Decimal("2585"))


@pytest.mark.parametrize("language", ["hi", "pa", "en"])
def test_weight_truth_matches_the_spoken_quintal_and_kilo_parts(language):
    transcript = f"{number_words(25, language)} {number_words(85, language)}"

    result = recheck.classify_field(transcript, 2585, 2585, "total_kg")

    assert result["category"] == "heard right by both"


def test_empty_transcript_is_not_treated_as_a_recogniser_hit():
    result = recheck.classify_field("", 2585, 2585, "total_kg")

    assert result["recogniser_heard_truth"] is False
    assert result["category"] == "only the agent heard it"


def test_missing_transcript_is_counted_in_report(tmp_path):
    audio_dir, runs_path, _ = _inputs(tmp_path)
    report = recheck.build_report(
        audio_dir=audio_dir, runs_path=runs_path, transcriber=FakeTranscriber(""),
    )

    assert report["runs"][0]["transcript_missing"] is True
    assert report["summary"][0]["counts"]["agent_only"] == 1


def test_build_report_groups_by_language_noise_and_field(tmp_path):
    audio_dir, runs_path, audio_path = _inputs(tmp_path)
    transcriber = FakeTranscriber("25 85 12.5 2585")

    report = recheck.build_report(
        audio_dir=audio_dir, runs_path=runs_path, transcriber=transcriber,
    )

    assert transcriber.calls == [audio_path]
    assert report["model"] == "offline-fixture-v1"
    assert report["runs"][0]["fields"]["total_kg"]["category"] == "heard right by both"
    assert report["runs"][0]["fields"]["rate_per_quintal"]["category"] == "heard right by both"
    assert {row["field"] for row in report["summary"]} == {
        "total_kg", "moisture_pct", "rate_per_quintal",
    }
    assert all(row["language"] == "hi" and row["noise"] == "mandi_5db" for row in report["summary"])
    markdown = recheck.render_markdown(report)
    assert "The recogniser's own errors are not measured." in markdown
    assert "offline-fixture-v1" in markdown
    assert "Weight (kg)" in markdown


def test_missing_first_proposal_is_left_unscored(tmp_path):
    audio_dir, runs_path, _ = _inputs(tmp_path, run=_run(first_proposal=None))
    report = recheck.build_report(
        audio_dir=audio_dir, runs_path=runs_path, transcriber=FakeTranscriber("2585 12.5"),
    )

    assert all(
        field["category"] is None
        for field in report["runs"][0]["fields"].values()
    )
    assert all(row["counts"]["unscored"] == 1 for row in report["summary"])


def test_refuses_audio_directory_not_recorded_in_manifest(tmp_path):
    audio_dir, runs_path, _ = _inputs(
        tmp_path,
        manifest={
            "args": {"split": "dev", "save_audio": str(tmp_path / "other-audio")},
            "plumbing_only": False,
            "tts": {"offline_stand_in": False},
        },
    )
    transcriber = FakeTranscriber("2585 12.5")

    with pytest.raises(ValueError, match="audio directory does not match"):
        recheck.build_report(audio_dir=audio_dir, runs_path=runs_path, transcriber=transcriber)

    assert transcriber.calls == []


def test_refuses_duplicate_saved_run_before_transcribing(tmp_path):
    audio_dir, runs_path, _ = _inputs(tmp_path)
    run_line = runs_path.read_text(encoding="utf-8")
    runs_path.write_text(run_line + run_line, encoding="utf-8")
    transcriber = FakeTranscriber("2585 12.5")

    with pytest.raises(ValueError, match="Duplicate saved-audio run"):
        recheck.build_report(audio_dir=audio_dir, runs_path=runs_path, transcriber=transcriber)

    assert transcriber.calls == []


@pytest.mark.parametrize(
    ("manifest", "run", "message"),
    [
        (
            {
                "args": {"split": "dev"},
                "plumbing_only": True,
                "tts": {"offline_stand_in": False, "model": "fixture-tts"},
            },
            None,
            "plumbing-only",
        ),
        (
            {
                "args": {"split": "dev"},
                "plumbing_only": False,
                "tts": {"offline_stand_in": True, "model": "fixture-tts"},
            },
            None,
            "synthetic TTS provenance",
        ),
        (
            None,
            _run(synthetic_fallback=True),
            "plumbing-only",
        ),
    ],
)
def test_refuses_plumbing_or_stand_in_audio_before_transcribing(tmp_path, manifest, run, message):
    audio_dir, runs_path, _ = _inputs(tmp_path, manifest=manifest, run=run)
    transcriber = FakeTranscriber("2585 12.5")

    with pytest.raises(ValueError, match=message):
        recheck.build_report(audio_dir=audio_dir, runs_path=runs_path, transcriber=transcriber)

    assert transcriber.calls == []


def test_sarvam_transcriber_uses_mock_transport_not_a_network_call(tmp_path):
    audio_path = tmp_path / "clip.wav"
    sf.write(audio_path, np.zeros(1600, dtype=np.float32), 16000, subtype="PCM_16")
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json={"transcript": "two thousand five hundred eighty five"})

    client = httpx.Client(transport=httpx.MockTransport(respond))
    transcriber = recheck.SarvamTranscriber("test-key-not-a-secret", client=client)
    transcript = transcriber.transcribe(audio_path)
    client.close()

    assert transcript == "two thousand five hundred eighty five"
    assert len(requests) == 1
    assert requests[0].headers["api-subscription-key"] == "test-key-not-a-secret"
    assert b"saaras:v4" in requests[0].content


def test_gemini_transcriber_deletes_uploaded_file_and_uses_transcribe_model(tmp_path):
    audio_path = tmp_path / "clip.wav"
    audio_path.write_bytes(b"fixture audio")
    calls = {}

    class FakeFiles:
        def upload(self, *, file):
            calls["uploaded"] = file
            return SimpleNamespace(name="files/test-audio")

        def delete(self, *, name):
            calls["deleted"] = name

    class FakeInteractions:
        def create(self, **kwargs):
            calls["interaction"] = kwargs
            return SimpleNamespace(output_text="2585")

    fake_client = SimpleNamespace(files=FakeFiles(), interactions=FakeInteractions())
    transcriber = recheck.GeminiTranscriber("test-key-not-a-secret", client=fake_client)

    assert transcriber.transcribe(audio_path) == "2585"
    assert calls["uploaded"] == audio_path
    assert calls["deleted"] == "files/test-audio"
    assert calls["interaction"]["model"] == recheck.GEMINI_MODEL


@pytest.mark.parametrize(("paid_flag", "key_present"), [(False, False), (False, True), (True, False)])
def test_cli_refuses_paid_call_without_flag_or_api_key(
    monkeypatch, tmp_path, capsys, paid_flag, key_present,
):
    if key_present:
        monkeypatch.setenv("SARVAM_API_KEY", "test-key-not-a-secret")
    else:
        monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    monkeypatch.setattr(
        recheck,
        "SarvamTranscriber",
        lambda *_args, **_kwargs: pytest.fail("transcriber must not be constructed"),
    )
    argv = [
        "--audio-dir", str(tmp_path / "audio"),
        "--runs", str(tmp_path / "dev.jsonl"),
        "--recogniser", "sarvam",
        "--out", str(tmp_path / "report.md"),
        "--json", str(tmp_path / "report.json"),
    ]
    if paid_flag:
        argv.append("--i-know-this-calls-a-paid-api")

    assert recheck.main(argv) == 2
    error = capsys.readouterr().err
    assert "SARVAM_API_KEY" not in error if not paid_flag else "SARVAM_API_KEY is required" in error
    assert not (tmp_path / "report.md").exists()


def test_help_names_api_keys_without_showing_values(capsys):
    with pytest.raises(SystemExit, match="0"):
        recheck.main(["--help"])

    help_text = capsys.readouterr().out
    assert "SARVAM_API_KEY" in help_text
    assert "GEMINI_API_KEY" in help_text
    assert "--i-know-this-calls-a-paid-api" in help_text
