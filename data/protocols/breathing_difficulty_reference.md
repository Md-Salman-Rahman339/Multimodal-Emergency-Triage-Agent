# Breathing Difficulty Emergency Intake Reference (Academic Simulation Draft)

> **Scope and Approval Notice:** Original synthetic educational workflow note for the
> Multimodal Emergency Triage Agent university AI Lab simulation. Not a clinical
> guideline, not medically validated, and never for real emergencies.
> **Status:** `draft` — **PENDING TEAM AND SUPERVISOR APPROVAL** (replace or
> supplement with supervisor-approved public educational sources before indexing).

## 1. Purpose and Simulation Scope

This reference supports simulated Bangla and Banglish emergency intake when a caller
reports shortness of breath, asthma distress, or absent breathing (`শ্বাসকষ্ট` /
`shashkoshto` / `breathing_difficulty` / `শ্বাস নিচ্ছে না`). The system organizes
reported facts for a human operator and does not provide medical diagnosis or
clinical treatment instructions.

## 2. Intake Information Checklist

Operators verify the structured extraction output against the raw text or editable
ASR transcript:

- **Breathing state:** Distinguish explicitly stated `difficult` versus `absent`
  breathing; if breathing is not mentioned, preserve `unknown`.
- **Consciousness state:** Record `conscious` or `unconscious` only when explicitly
  described; do not infer unconsciousness solely from severe breathing distress.
- **Reported symptoms:** Capture explicit codes such as `breathing_difficulty`,
  `asthma`, or `chest_pain`.
- **Location and age:** Preserve `null` when absent and show missing fields
  prominently so the operator can request clarification.

## 3. Deterministic Resource and Escalation Rules (Simulation)

All routing, availability, and eligibility calculations are performed by
deterministic Python services:

- **Facility preference rule (simulated):** Reports indicating `breathing_difficulty`
  or `breathing=absent` require `er_basic` and `ventilator` capabilities in the
  simulated hospital eligibility filter.
- **Ambulance selection (simulated):** Only `available` ambulances with positive crew
  count and a valid road path are candidates; unavailable or unreachable units appear
  in the excluded list with reasons.
- **Escalation triggers:** Absent breathing, missing location, low ASR transcript
  confidence, or zero eligible hospitals raise explicit safety flags and hold the
  case in `pending_review`.

## 4. Operator Communication Boundaries

- Never invent hospital ventilator availability or travel times outside tool outputs.
- Keep all summaries grounded in extracted fields and retrieved protocol chunks.
- **[APPROVAL / SOURCE PLACEHOLDER]:** Supervisor or team must review this draft and
  either approve it as synthetic simulation text or supply an approved public
  educational source with verified license and URL.
