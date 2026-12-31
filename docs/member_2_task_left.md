# Member 2 - Remaining Tasks for Strict Full Completion

Date: 2026-12-31
Status: Member 2 implementation (M2-01 to M2-13) is implemented and verified offline
(395 tests pass, Ruff/mypy/format clean, dataset/audio validation pass). The items
below are the remaining gaps between **"implemented and offline-verified"** and
**"strict full completion"** (real-model validation, human sign-off, real TTS,
cross-member wiring and optional data-quality refinement).

Use this document as an execution checklist. Do not mark an item complete without
the stated evidence; do not invent metrics, download/commit secrets, or force-push.

---

## 0. Priority Order and Estimated Effort

| Order | Item | Why this order | Est. effort |
|---:|---|---|---:|
| 1 | Item 4 - Real TTS/audio dataset | Real ASR WER needs intelligible speech, not formant tones | 4-8 h |
| 2 | Item 1 - Real faster-whisper verification | Depends on real speech clips; produces measured WER | 4-8 h (+ model download) |
| 3 | Item 2 - Real LLM extraction verification | Independent; needs provider credentials | 4-8 h (+ API cost) |
| 4 | Item 6 - Data-quality refinement | Do before freezing final evaluation numbers | 3-6 h |
| 5 | Item 3 - Dataset human review/sign-off | Must review final regenerated labels | 2-4 h |
| 6 | Item 5 - Full M1/M3/M4 integration | Largest; depends on M4 implementation and M1 wiring | M4/M1 scope |

Suggested execution: **Item 6 -> Item 3 -> Item 4 -> Item 1 -> Item 2 -> Item 5**.
The order above puts real speech first for ASR evaluation, but the final dataset
should be frozen (Items 6 and 3) before recording final WER/extraction metrics.

Branch workflow for changes: implement/test locally, commit with conventional
messages on your working branch, verify offline suite, push branch, open PR/merge to
`main`, rerun verification on `main`, push `main`. Never force-push.

---

## Item 1 - Real faster-whisper Verification (M2-09 / M2-10)

### What is left
- `FasterWhisperAdapter` is implemented with lazy cached model loading, but real
  `faster-whisper` package/model weights were never installed/downloaded/run.
- Only mocked-model tests (`tests/unit/test_asr.py`) verify adapter behavior.
- Real ASR WER (per-clip, aggregate, language/condition groups) is **not yet measured**.

### Prerequisites
- Working `faster-whisper` install and internet/offline model cache for the first
  weight download. CPU is supported; no GPU required.
- Real intelligible speech clips with gold transcripts (complete Item 4 first; do not
  report WER on the existing synthetic formant waveforms as ASR accuracy).
- Disk space for model weights (roughly hundreds of MB for `base`/`small`).
- Do not commit model weights (`models/`, cache dirs are already gitignored).

### Steps
1. Install optional ASR dependencies in the local environment:
   ```powershell
   .venv\Scripts\python.exe -m pip install faster-whisper soundfile
   .venv\Scripts\python.exe -c "import faster_whisper; print(faster_whisper.__version__)"
   ```
2. Run offline unit tests first to ensure the code path is intact:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -m pytest -q tests/unit/test_asr.py tests/evaluation/test_asr_metrics.py
   ```
3. Download/run a small model and verify a real clip manually:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -c "from triage.speech import FasterWhisperAdapter; a=FasterWhisperAdapter(model_size='base', device='cpu', compute_type='int8'); r=a.transcribe('data/audio/clips/aud-0001.wav', language='bn'); print(r.status, r.language, r.model_name, r.text[:200])"
   ```
   - First call downloads weights into the Hugging Face cache; keep the cache out of Git.
   - Resource note: CPU `int8` `base` is lighter/faster; `small` (default) is
     heavier but usually more accurate; `medium` needs more RAM. Test on the target
     laptop and record model/device/compute_type used.
4. Run the manifest evaluation against **real speech clips** (Item 4):
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe scripts\run_evaluation.py --manifest data/audio/manifest.jsonl --transcribe-model base --out experiments/m2_wer_base.json
   ```
   If existing manifest still points to formant fixtures, wait until Item 4 replaces
   them with TTS/recorded synthetic speech. The report clearly notes formant fixtures
   are plumbing-only; do not paste that WER as real ASR performance.
5. Optional (recommended): add a marked slow integration test guarded by an
   environment flag such as `RUN_REAL_ASR=1`, e.g. `tests/integration/test_real_asr.py`:
   - skip unless `RUN_REAL_ASR=1` and `faster-whisper` installed;
   - transcribe a small real clip, assert `status == "ok"` and non-empty text;
   - compute WER via `triage.evaluation.compute_wer`, do not assert an arbitrary
     accuracy threshold until measured;
   - record model/device/compute/runtime metadata in output.
6. Record measured results (model size, device, compute type, clip count, per-clip
   and aggregate WER, by-language and by-condition groups, runtime, date) in
   `docs/09_ASR_IMPLEMENTATION.md` section 12 / `docs/member_2_readme.md` section 11
   and `docs/project-status.md`. Update only with actual measured values.

### Acceptance criteria
- `faster-whisper` installed and real weights loaded successfully on CPU.
- `FasterWhisperAdapter.transcribe` returns real `TranscriptResult` with `status="ok"`
  for at least one real speech clip and metadata (model/language/runtime).
- Real speech manifest (>=30 clips) evaluated with `scripts/run_evaluation.py`;
  measured WER artifacts saved under `experiments/` (gitignored) and documented.
- No model weights or audio binaries committed; default tests remain offline.
- If model download/network/hardware is blocked, record the exact error and mark the
  item blocked instead of faking results.

---

## Item 2 - Real LLM Extraction Verification (M2-06 / M2-07 / M2-12)

### What is left
- `src/triage/llm/` HTTPX adapter and prompts are implemented and tested only with
  `httpx.MockTransport` / `FakeLLMClient`; no real provider call was made.
- LLM-only and hybrid extraction accuracy are **not yet measured**; no real API
  credentials used.

### Prerequisites
- A provider credential and endpoint compatible with `/chat/completions` JSON mode
  (OpenAI-compatible API), or a local OpenAI-compatible server.
- **Important security fix first:** `.env` is currently **not listed in
  `.gitignore`** (only `.env.example` is un-ignored). Before creating `.env`, add
  `.env` and `.env.*` (except `.env.example`) to `.gitignore` and verify with
  `git status` that `.env` is untracked. Never commit real keys.
- Provider rate/cost limits understood; use dev split first.

### Steps
1. Add `.env` ignore rules and configure local `.env` (never commit):
   ```text
   LLM_PROVIDER=openai-compatible
   LLM_MODEL=<your-model>
   LLM_API_KEY=<your-secret>
   LLM_BASE_URL=https://<provider>/v1
   LLM_TIMEOUT_SECONDS=30
   LLM_MAX_RETRIES=2
   ```
2. Verify safety/offline tests:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -m pytest -q tests/unit/test_llm_client.py tests/unit/test_extraction.py
   ```
3. Verify a real provider call directly and inspect errors/grounding:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -c "from triage.config.settings import Settings; from triage.llm import create_llm_client; from triage.nlp import LLMExtractor, HybridExtractor; s=Settings(); c=create_llm_client(s); print('ready', bool(c)); r=LLMExtractor(c).extract('Mirpur 10, age 45, chest pain, conscious, breathing is normal'); print(r.fields.model_dump(mode='json')); print('errors', r.errors)"
   ```
   - Check `rejected:*`/`conflict:*` errors are sensible; no API key appears in
     errors/logs.
   - Confirm timeout/invalid JSON/extra-key behavior with a bad model if desired.
4. Measure regex vs LLM vs hybrid on the **dev** split (and once on test after
   freezing, never tune on test). `scripts/run_evaluation.py --split dev` currently
   evaluates `RegexExtractor` only; add an `--extractor {regex,llm,hybrid}` option or
   run this script logic:
   ```python
   from triage.config.settings import Settings
   from triage.llm import create_llm_client
   from triage.nlp import RegexExtractor, LLMExtractor, HybridExtractor
   from triage.evaluation import compare_extraction_methods
   from scripts.run_evaluation import load_scenario_split, gold_to_patient_fields

   settings = Settings()
   client = create_llm_client(settings)
   records = load_scenario_split("dev")
   gold = [gold_to_patient_fields(r["gold"]) for r in records]
   methods = {
       "regex": RegexExtractor(),
       "llm": LLMExtractor(client),
       "hybrid": HybridExtractor(client),
   }
   preds = {
       name: [ex.extract(str(r["text"])).fields for r in records]
       for name, ex in methods.items()
   }
   reports = compare_extraction_methods(gold, preds)
   # Save reports under experiments/ and inspect errors, fabricated rate, latency.
   ```
   - Prefer batching/rate limiting and cache raw LLM responses under `experiments/`
     (gitignored) so metrics are reproducible; never store API keys in artifacts.
   - Record number of calls, model/provider, temperature (currently 0.0), date,
     split size, prompt version, and failures.
5. Update `docs/10_NLP_EXTRACTION.md` section 11 / `docs/member_2_readme.md` section
   11 / `docs/project-status.md` with actual measured regex/LLM/hybrid metrics and
   honest limitations. If no credentials are available, write "Not yet measured
   (blocked: no provider credentials)" and leave the item open.
6. Optional cross-member experiment: M3's `run_rag_vs_llm_experiment` now sees
   `triage.llm` adapter ready when settings are configured; pass a real client
   explicitly:
   ```python
   from triage.llm import create_llm_client
   from triage.evaluation.rag_vs_llm_experiment import run_rag_vs_llm_experiment
   report = run_rag_vs_llm_experiment(llm_client=create_llm_client(), used_real_model=True)
   ```
   Human rubric scoring and two-rater agreement remain human work; do not fabricate
   scores.

### Acceptance criteria
- Real provider call succeeds with configured `.env`; no secret leakage in code,
  artifacts, logs or errors.
- LLM and hybrid extraction evaluated on dev (and once on test after freeze) with
  precision/recall/F1, exact match, missing-field accuracy and fabricated-value rate
  reported for each method.
- Grounding rejects fabricated values on real outputs; prompt-injection fixtures still
  cannot alter state/fields.
- Measured results and config documented; default tests still make zero network calls.
- If blocked by missing credentials/service, record reason and leave item open.

---

## Item 3 - Human Review and Sign-off of Datasets (M2-01 / M2-12)

### What is left
- `data/scenarios/REVIEW.md` checkboxes are unchecked; labels are synthetic and
  need second-member/supervisor review before final evaluation claims.
- Review must happen after any label/generator changes (Items 4/6).

### Steps
1. Assign two reviewers (at least one team member other than the generator author;
   supervisor where required).
2. Review procedure:
   - Sample at least 20 records per split across all 7 categories and 3 languages;
   - For each sample verify `text` explicitly supports every gold field:
     `location_text` appears in text; `age_years` explicit numeric/age phrase;
     `reported_symptoms` explicit (and negated phrases are not in gold); consciousness
     and breathing explicitly stated or `unknown`; `missing_fields` matches derived
     values;
   - Review `minimal`/`ambiguous`/`contradictory` families for intended
     unknown/conflict behaviour;
   - Check no PII (phone/email/long IDs/real names); synthetic only;
   - Check template families do not cross splits and split hashes in `splits.json`.
3. Record findings: reviewer names, date, sampled IDs, issues found, fixes applied in
   `data/scenarios/REVIEW.md`; tick the three checkboxes only after completion.
4. If changes are needed: update `scripts/generate_scenarios.py`, regenerate data
   (`python scripts/generate_scenarios.py`), rerun validation/tests, commit new
   `splits.json` hashes and `REVIEW.md`; re-measure extraction metrics and update docs.
5. Run:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe scripts\validate_data.py
   .venv\Scripts\python.exe -m pytest -q tests/unit/test_scenarios_dataset.py
   ```

### Acceptance criteria
- `data/scenarios/REVIEW.md` checkboxes checked with reviewer names/date and notes.
- All sampled labels match review criteria; any fixes regenerated and validated.
- `splits.json` hashes updated after any change; dataset remains 180-220 scenarios
  with 7 categories/3 languages and no leakage.
- Docs report that human review is complete (or explicitly note pending review).

---

## Item 4 - Real TTS / Intelligible Synthetic Audio Dataset (M2-02)

### What is left
- Current audio generator creates deterministic speech-like formant waveforms; they
  test format/decoding/pipeline plumbing but are **not intelligible speech**.
- For real ASR evaluation, clips must contain spoken Bangla/Banglish/English (or a
  clearly documented subset where a voice exists).

### Options (choose one and document)
| Option | Offline? | Bangla support | Notes |
|---|---|---|---|
| `pyttsx3` / Windows SAPI5 | Yes | Only if a Bangla voice is installed | Fast, CPU; check available voices; record voice id |
| `edge-tts` / cloud TTS | No (network) | Yes, multiple voices | Store generation config; check terms; not offline CI |
| Local model (MMS-TTS/Bark/Coqui) | Yes after weights | Depends on model | Heavier install; document resources/license |
| Synthetic recorded clips | Yes | Yes if a consenting speaker | No real patient data; document consent/synthetic scope |

### Steps
1. Install chosen engine in the local environment only (do not add large/optional
   engines as hard runtime dependencies unless approved):
   ```powershell
   # Example: offline Windows SAPI
   .venv\Scripts\python.exe -m pip install pyttsx3
   ```
2. Extend `scripts/generate_audio.py` with an explicit engine option (current CLI has
   no `--engine`; default remains deterministic formant):
   - add `--engine {synthetic,pyttsx3,edge-tts}` (or chosen engine);
   - for each selected scenario, synthesize speech to a temporary WAV, convert to
     16 kHz mono PCM WAV (`preprocess_audio` logic or resample helper), write clip to
     `data/audio/clips/<audio_id>.wav`;
   - if an engine cannot render a requested language, either record a clearly marked
     fallback (`synthetic_formant`) or skip that language and document the coverage gap
     in `generation_config.json`/manifest; **never claim TTS if it was not used**;
   - record truthful manifest fields: `engine`, `engine_version`, `voice`,
     `parameters` (rate/volume/pitch/language), `checksum`, `synthetic: true`.
3. Regenerate a balanced dataset (30-50 clips; aim ~12 per language, clean+noisy
   alternating; noise added deterministically with fixed seed):
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe scripts\generate_audio.py --engine pyttsx3 --count 36 --seed 20261228
   .venv\Scripts\python.exe scripts\generate_audio.py --validate
   ```
   (If TTS output is not byte-deterministic across runs, document that and keep
   manifest/config/params; do not claim byte-reproducible TTS.)
4. Update `data/audio/README.md`, `data/audio/generation_config.json` and `docs/09`
   with the actual engine/voice/language coverage and limitations; keep WAV binaries
   gitignored (only manifest/config tracked).
5. Only after this should Item 1 compute real ASR WER.

### Acceptance criteria
- `manifest.jsonl` contains 30-50 clips with gold transcripts, clean/noisy conditions,
  16 kHz mono WAV, checksums, and truthful engine/voice metadata.
- Bangla/Banglish/English coverage is documented (all three if voices exist;
  otherwise explicit limitation).
- `python scripts/generate_audio.py --validate` passes.
- Audio binaries not committed; no real patient recordings; no unapproved copyrighted
  voice/audio.

---

## Item 5 - Full Cross-Member Integration (M2-13 / M1 / M4)

### What is left
- M4 `src/triage/routing/` and `src/triage/resources/` are still placeholders; M2
  integration tests use deterministic fake M4 services.
- M1 `create_app` default pipeline still uses `_UnavailableOrchestrator`; default API
  review/audit routes bypass M3 `GuardedReviewRepository`/`GuardedAuditRepository`
  (audit defects DEF-X-002/DEF-M3-001; see `docs/audit/CRITICAL_DEFECTS.md`).
- `scripts/run_evaluation.py` is a reference M2 runner; M4 dashboard/provider needs
  the final evaluation pipeline artifact.

### Steps
1. **M4 implement routing/resources** (or agree ownership):
   - `routing`: load `data/graph/nodes.csv`/`edges.csv`; implement Dijkstra and heap
     A* with admissible Euclidean/speed heuristic; return core `RouteResult`; tests
     for shortest paths, unreachable nodes, heuristic admissibility, route comparison.
   - `resources`: `AmbulanceService.recommend(origin_node_id)` filter
     `status == available` (and configured rules), compute route, build
     `AmbulanceRecommendation` with exclusion reasons; `HospitalService.recommend(
     origin_node_id, required_facilities)` filter open/ED-active/capacity/free-beds/
     facility/beds and rank by route cost; build `HospitalRecommendation`.
   - load catalogs from M1 SQLite repositories (`SQLiteAmbulanceRepository`,
     `SQLiteHospitalRepository`) or `data/graph` fixtures; pass `ambulance_catalog`
     and `hospital_catalog` to `TriageOrchestrator` so SR-11/SR-13/SR-15 enforce
     availability/eligibility (also consider making validator fail closed when
     catalogs are missing).
2. **Composition root** (build a real app instead of default 503):
   ```python
   from pathlib import Path
   from triage.config.settings import Settings
   from triage.agent import TriageOrchestrator
   from triage.nlp import HybridExtractor
   from triage.llm import create_llm_client
   from triage.speech import FasterWhisperAdapter
   from triage.rag import E5Embedder, FAISSRetriever
   from triage.safety import GuardedAuditRepository, GuardedReviewRepository
   from triage.storage.db import init_db
   from triage.storage.repository import (
       SQLiteAmbulanceRepository, SQLiteCaseRepository,
       SQLiteHospitalRepository, SQLiteRecommendationRepository,
       SQLiteReviewRepository,
   )
   from triage.storage.audit import SQLiteAuditRepository
   from triage.api.main import create_app

   settings = Settings()
   init_db(settings.db_path)
   # Build real index first:
   # python scripts/build_index.py --include-drafts --out data/index
   retriever = FAISSRetriever.from_directory(
       Path("data/index"),
       embedder=E5Embedder(settings.embedding_model),
       validate_model_name=True,
   )
   raw_audit = SQLiteAuditRepository(settings.db_path)
   raw_reviews = SQLiteReviewRepository(settings.db_path)
   cases = SQLiteCaseRepository(settings.db_path)
   orchestrator = TriageOrchestrator(
       extractor=HybridExtractor(create_llm_client(settings)),
       asr_adapter=FasterWhisperAdapter(
           model_size=settings.whisper_model_size,
           device="cpu",
           compute_type="int8",
       ),
       retriever=retriever,
       ambulance_service=RealAmbulanceService(...),   # M4
       hospital_service=RealHospitalService(...),     # M4
       case_repo=cases,
       audit_repo=GuardedAuditRepository(raw_audit),
       recommendation_repo=SQLiteRecommendationRepository(settings.db_path),
       ambulance_catalog=ambulance_catalog,           # M4/M1 loaded
       hospital_catalog=hospital_catalog,             # M4/M1 loaded
       location_aliases=load_location_aliases_map(),  # data/graph/location_aliases.json
   )
   app = create_app(
       settings=settings,
       orchestrator=orchestrator,
       cases=cases,
       audit=raw_audit,
       reviews=GuardedReviewRepository(raw_reviews, cases),
   )
   ```
   - Replace `RealAmbulanceService`/`RealHospitalService`/loaders with actual M4
     modules/classes once implemented; use `triage.nlp.load_location_aliases` or load
     `data/graph/location_aliases.json` in the composition root.
   - Load `location_aliases` mapping (alias -> node) for orchestrator resolution; M3
     currently only resolves exact lowercased location_text unless mapping injected.
3. **M1 API/storage wiring fixes** (from audit):
   - default `create_app` should wrap `SQLiteAuditRepository` and
     `SQLiteReviewRepository` with M3 guards or enforce human-only reviewer (`agent`,
     `system`, `bot` rejected) in `SQLiteReviewRepository.record_decision`;
   - `EmergencyService` should use wrapped audit repository and not swallow audit
     append failures; add combined transactional finalization for
     audit+recommendation+case status if required.
4. **M4 evaluation/dashboard**:
   - Keep `scripts/run_evaluation.py` as reference or move its functions into M4
     runner; produce `experiments/<run>/metrics.json` (status, extraction metrics,
     WER, config) compatible with `FileEvaluationSummaryProvider` in `triage.api.deps`;
   - ensure dashboard shows measured values only or `not_measured` state.
5. **End-to-end integration tests**:
   - Text: API `POST /api/emergency/text` → M3 orchestrator → M2 extractor →
     M3 retrieval → M4 routing/resources → safety → pending_review → human
     approve/reject → audit order/redaction.
   - Audio: API upload → temp file → `FasterWhisperAdapter` (fake or real) →
     transcript → extraction → ...; file deleted after processing.
   - Verify no case reaches `approved` without human review/record; audit events
     ordered/redacted; failure paths emit `error` and remain review/failed.
   - Run full suite on integrated `main`.

### Acceptance criteria
- Real `TriageOrchestrator` wired in `create_app` with real M2/M3/M4 adapters and
  catalogs; default app no longer returns 503 for pipeline routes.
- End-to-end text and audio tests pass with real modules (offline fakes only where
  explicitly optional, e.g., real LLM/ASR slow tests).
- M4 evaluation artifact/dashboard pipeline reads measured metrics; no fake dashboard
  numbers.
- Audit/SR-17/SR-19 end-to-end wiring verified (default API rejects bot reviewer,
  redacts audit payloads, fail-closed writes).
- Full quality suite passes on `main`; pushed.

---

## Item 6 - Data-Quality Refinement (Optional but Recommended)

### What is left
1. **Label convention overlap:** breathing-status phrases (e.g., "difficulty
   breathing", "শ্বাস নিতে কষ্ট হচ্ছে") also match `SYMPTOM_KEYWORDS`
   `breathing_difficulty`; generator gold symptom slot may omit that code while gold
   `breathing` is `difficult`, producing measured symptom false positives on synthetic
   dev (fabricated rate ~5%). Decide one convention:
   - **Option A:** include `breathing_difficulty` in gold `reported_symptoms`
     whenever such a phrase is rendered; or
   - **Option B:** exclude breathing-status-only phrases from the symptom keyword map
     and keep `breathing` separate; document the choice in `docs/10`.
   Implement consistently in generator gold labels and/or `regex_extractor` maps; add
   tests for both positive/negated forms; regenerate dataset/splits/hashes/review and
   re-measure metrics.
2. **Audio language balance:** current manifest is bangla 17 / banglish 15 / english 4
   despite 36 clips. Fix `_select_scenarios` in `scripts/generate_audio.py` to select
   balanced per-language counts (e.g., 12/12/12), add a test asserting each language
   present and reasonably balanced, regenerate manifest/config/checksums; update
   `data/audio/README.md` and docs.
3. **Dataset consistency tests:** add a generator/data test asserting explicit gold
   consistency for rendered phrases (symptom phrase count vs gold, breathing clause vs
   gold, age phrase vs gold), and no duplicate/family leakage after any change.

### Acceptance criteria
- A single documented convention; regenerated dataset passes `validate_data.py` and
  tests; measured regex metrics improve/are honestly re-reported.
- Audio manifest language/condition counts as intended; `generate_audio.py --validate`
  passes.
- Docs reflect new hashes/counts/metrics; no silent data edits.

---

## Final Completion Checklist

- [ ] Item 6 complete; dataset/audio regenerated, validated, hashes updated
- [ ] Item 3 complete; `data/scenarios/REVIEW.md` signed by reviewers
- [ ] Item 4 complete; intelligible TTS/recorded synthetic clips generated and manifest
      documents engine/voice/language limits
- [ ] Item 1 complete; real faster-whisper run and measured WER artifacts documented
- [ ] Item 2 complete; real LLM metrics (regex/LLM/hybrid) measured and documented;
      `.env` ignored and never committed
- [ ] Item 5 complete; M4 routing/resources + M1 wiring + real end-to-end tests
- [ ] Full verification on `main`: `pytest`, `ruff check`, `ruff format --check`,
      `mypy`, `validate_data.py`, `generate_audio.py --validate`,
      `check_sensitive_files.py`
- [ ] Docs updated with actual measured results/config/date; no fabricated numbers
- [ ] Changes committed, pushed to working branch, merged to `main`, verification
      rerun on `main`, `main` pushed

## Do Not Do

- Do not commit `.env`, API keys, model weights, audio binaries or patient data.
- Do not report mocked/fake/model-placeholder results as real-model metrics.
- Do not tune prompts/thresholds on the held-out test split.
- Do not force-push, delete `salman`, or bypass human review/audit safety gates.
- Do not claim completion for an item without artifacts/commands/evidence in this file
  or the linked docs.
