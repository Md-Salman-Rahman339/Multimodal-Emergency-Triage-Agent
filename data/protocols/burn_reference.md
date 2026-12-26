# Burn Injury Intake Reference (Academic Simulation Draft)

> **Scope and Approval Notice:** Original synthetic educational workflow note for the
> Multimodal Emergency Triage Agent university AI Lab simulation. Not a clinical
> guideline, not medically validated, and never for real emergencies.
> **Status:** `draft` — **PENDING TEAM AND SUPERVISOR APPROVAL** (replace or
> supplement with supervisor-approved public educational sources before indexing).

## 1. Purpose and Simulation Scope

This reference supports simulated Bangla and Banglish emergency intake when a caller
reports fire, scald, electrical, or chemical burn injuries (`আগুনে পুড়ে গেছে` /
`pure geche` / `burn`). The workflow extracts structured facts, checks simulated
hospital burn-unit availability, and escalates every recommendation to a human
operator.

## 2. Intake Information Checklist

- **Reported symptoms:** Record `burn` along with any co-occurring explicit symptoms
  such as `breathing_difficulty` (for example smoke inhalation reports) or
  `bleeding`.
- **Breathing and consciousness:** Preserve `unknown` whenever not explicitly stated
  in the input text or transcript.
- **Location and age:** Capture stated area/landmark and age in years; list any
  absent fields under `missing_fields`.

## 3. Deterministic Resource and Eligibility Rules (Simulation)

- **Facility preference rule (simulated):** Reports containing `burn` require
  `er_basic` and `burn_unit` in the deterministic hospital filter.
- **Exclusion reporting:** Hospitals that are open and nearby but lack `burn_unit`
  must be explicitly listed under `excluded` with a clear reason rather than silently
  omitted or recommended.
- **Fallback escalation:** If no open hospital with `burn_unit` and available ED beds
  is reachable, return an empty ranked list, preserve all exclusion reasons, raise a
  safety escalation flag, and require human operator action.

## 4. Operator Communication Boundaries

- Never prescribe ointments, home remedies, or clinical burn treatment steps.
- Only cite retrieved protocol chunks returned by the verified index.
- **[APPROVAL / SOURCE PLACEHOLDER]:** Supervisor or team must review this draft and
  either approve it as synthetic simulation text or supply an approved public
  educational first-aid source with verified license and URL.
