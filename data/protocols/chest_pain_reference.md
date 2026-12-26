# Chest Pain Emergency Intake Reference (Academic Simulation Draft)

> **Scope and Approval Notice:** Original synthetic educational workflow note for the
> Multimodal Emergency Triage Agent university AI Lab simulation. Not a clinical
> guideline, not medically validated, and never for real emergencies.
> **Status:** `draft` — **PENDING TEAM AND SUPERVISOR APPROVAL** (replace or
> supplement with supervisor-approved public educational sources before indexing).

## 1. Purpose and Simulation Scope

This reference supports simulated Bangla and Banglish emergency intake when a caller
reports chest pain (`বুকে ব্যথা` / `buke byatha` / `chest_pain`) or related cardiac
complaints. The assistant must never diagnose a heart attack or prescribe medication;
its role is to surface structured facts, highlight missing information, retrieve
approved workflow notes, and escalate to a human operator.

## 2. Intake Information Checklist

When a simulated report mentions chest pain, operators review the following
structured fields extracted from the message or transcript:

- **Location:** Exact area or landmark (for example `মিরপুর ১০` / `Mirpur 10`) mapped
  to a synthetic road graph node. If absent, mark `location` as missing and do not
  guess a neighborhood.
- **Reported symptoms:** Record explicit phrases such as `chest_pain`,
  `breathing_difficulty`, or `collapse` without inferring unstated symptoms.
- **Consciousness:** Record `conscious` or `unconscious` only when explicitly stated;
  otherwise preserve `unknown`.
- **Breathing:** Record `normal`, `difficult`, or `absent` only when stated;
  otherwise preserve `unknown`.
- **Age:** Record `age_years` only if stated explicitly; otherwise leave `null`.

## 3. Deterministic Resource and Escalation Rules (Simulation)

In this academic simulation, deterministic code—never the language model—handles
resource constraints and safety escalation:

- **Facility preference rule (simulated):** Reports with `chest_pain` map via
  deterministic configuration to hospitals providing `er_basic` and `cardiac_care`.
  Hospitals lacking `cardiac_care`, inactive emergency departments, zero free beds,
  or unreachable routes are listed as excluded with explicit reasons.
- **Mandatory human review:** Every recommendation remains in `pending_review` until
  an operator explicitly approves or rejects it.
- **Uncertainty handling:** Missing location, missing consciousness/breathing state,
  or no eligible cardiac-capable hospital triggers explicit escalation flags for the
  operator.

## 4. Operator Communication Boundaries

- Label all outputs as an academic simulation.
- Cite only retrieved protocol chunks returned by the RAG index.
- Do not recommend medications, dosages, or clinical interventions.
- **[APPROVAL / SOURCE PLACEHOLDER]:** Supervisor or team must review this draft and
  either approve it as synthetic simulation text or supply an approved public
  educational first-aid source with verified license and URL.
