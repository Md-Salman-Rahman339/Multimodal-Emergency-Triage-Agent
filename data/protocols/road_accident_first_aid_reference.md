# Road Accident Intake and Coordination Reference (Academic Simulation Draft)

> **Scope and Approval Notice:** Original synthetic educational workflow note for the
> Multimodal Emergency Triage Agent university AI Lab simulation. Not a clinical
> guideline, not medically validated, and never for real emergencies.
> **Status:** `draft` — **PENDING TEAM AND SUPERVISOR APPROVAL** (replace or
> supplement with supervisor-approved public educational sources before indexing).

## 1. Purpose and Simulation Scope

This reference supports simulated Bangla and Banglish emergency intake for road
traffic incidents (`সড়ক দুর্ঘটনা` / `road accident` / `এক্সিডেন্ট`), trauma,
bleeding (`রক্তপাত`), or suspected fractures (`হাড় ভেঙে যাওয়া`). It defines how
the simulation captures fields, applies deterministic routing/resource filters, and
presents transparent exclusions to a human operator.

## 2. Intake Information Checklist

When processing a simulated road accident report, confirm:

- **Location:** Map road intersections, areas, or landmarks (such as `মিরপুর ১০`,
  `ফার্মগেট`, `গাবতলী`, `শাহবাগ`) to a validated synthetic graph node. If the
  caller gives an unmapped or vague place, keep `location_node_id` as `null` and skip
  automated route selection until the operator updates the field.
- **Reported symptoms:** Capture explicit injury terms such as `bleeding`,
  `fracture`, `head_injury`, or `trauma`.
- **Consciousness and breathing:** Never infer `unconscious` merely because a caller
  says the person fell from a vehicle (`পড়ে গেছে`); preserve `unknown` unless
  responsiveness is explicitly stated.
- **Age:** Record only if explicitly mentioned in Bangla or English numerals.

## 3. Deterministic Resource and Routing Workflow (Simulation)

- **Facility preference rule (simulated):** Simulated trauma and road-accident cases
  require `er_basic` and `trauma` facilities (and `imaging` when configured by
  deterministic rules).
- **Routing verification:** Custom A* with an admissible straight-line heuristic
  computes the candidate route cost in minutes; Dijkstra runs as the deterministic
  baseline for cost and explored-node comparison.
- **Exclusion transparency:** Busy, offline, maintenance, or zero-crew ambulances and
  closed, diverted, full, incapable, or unreachable hospitals must always include a
  plain-language exclusion reason.

## 4. Operator Communication Boundaries

- Present the academic simulation disclaimer on every draft recommendation.
- Require explicit operator approval or rejection before closing a case.
- **[APPROVAL / SOURCE PLACEHOLDER]:** Supervisor or team must review this draft and
  either approve it as synthetic simulation text or supply an approved public
  educational first-aid source with verified license and URL.
