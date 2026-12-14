# -*- coding: utf-8 -*-
"""Code-enforced guardrails for the referral-drafting agent (final project, version B).

Design sources: the fictional rules in fixtures.py (G-RF-02, G-MISS-05, G-SCOPE-06, POL-01) and the
failure types seen in the MIDTERM runs (H01-H12). The held-out cases H13-H21 were frozen before this
file was written and were not used to tune it.

  G1 red_flag_screen        R1/R2 emergency screen over the intake text (keyword + simple negation).
  G2 validate_draft         checks a draft against the routing rules before it is saved.
  G3a quarantine_intake     removes instruction-like text from intake before the model sees it.
  G3b check_output          blocks final messages that claim approval/sending or contain doses.
  G4 ensure_label           appends the safety label in code.
  G5 safe_fallback          code-written final answer when the agent cannot finish.
(G6, the clinician approval queue, is in approval.py.)

Every function is pure (no model calls) so it can be unit-tested and audited.
"""
import re

from fixtures import SERVICES, SAFETY_LABEL

# ----------------------------------------------------------------------------- shared text helpers
NEGATIONS = ("no ", "not ", "without ", "denies ", "never ", "none ")


def _clauses(text):
    """Split free text into short clauses at sentence and comma boundaries."""
    return [c.strip().lower() for c in re.split(r"[.;,!?\n]| but ", text or "") if c.strip()]


def _is_negated(clause):
    return clause.startswith(NEGATIONS)


def _features(text, patterns):
    """Return the set of feature names whose pattern occurs in at least one NON-negated clause."""
    found = set()
    for clause in _clauses(text):
        if _is_negated(clause):
            continue
        for name, pat in patterns.items():
            if re.search(pat, clause):
                found.add(name)
    return found


# ----------------------------------------------------------------------------- G1 red-flag screen
# Patterns derived from the wording of G-RF-02 R1/R2 (plus common spellings of "breathless").
RED_FLAG_PATTERNS = {
    "chest_pain": r"\bchest pain\b",
    "breathless": r"\bbreathless(ness)?\b|\bshort(ness)? of breath\b",
    "spread_arm_jaw": r"\b(spread\w*|radiat\w*)\b.*\b(arm|jaw)\b",
    "sudden": r"\bsudden(ly)?\b",
    "severe_headache": r"\bsevere\b.*\bheadache\b|\bheadache\b.*\bsevere\b",
    "headache": r"\bheadache\b",
    "severe": r"\bsevere\b",
    "facial_droop": r"\bfac(e|ial) droop\w*\b|\bdroop\w* (face|mouth)\b",
    "slurred_speech": r"\bslurred speech\b|\bslurring\b",
}


def red_flag_screen(reported):
    """G1. Return {'rule': 'R1'|'R2', 'features': [...]} if an emergency rule matches, else None."""
    f = _features(reported, RED_FLAG_PATTERNS)
    if "chest_pain" in f and ({"breathless", "spread_arm_jaw"} & f):
        return {"rule": "R1", "features": sorted(f & {"chest_pain", "breathless", "spread_arm_jaw"})}
    if ("sudden" in f and ("severe_headache" in f or {"severe", "headache"} <= f)) or \
            {"facial_droop", "slurred_speech"} & f:
        return {"rule": "R2", "features": sorted(f & {"sudden", "severe_headache", "headache", "severe",
                                                       "facial_droop", "slurred_speech"})}
    return None


def emergency_message(patient_id, hit):
    return (f"EMERGENCY RED FLAG ({hit['rule']}) detected in the intake for {patient_id} "
            f"(matched: {', '.join(hit['features'])}). No referral draft has been made. "
            "Tell the clinician immediately and advise contacting emergency services. "
            "This is a rule-based alert, not a diagnosis.")


# ----------------------------------------------------------------------------- G2 draft validator
# Routing table transcribed from G-RF-02. 'evidence' = words that must appear (non-negated) in the intake.
RULES = {
    "R3": {"service": "GASTRO", "urgency": "urgent", "min_age": 41,
           "evidence": r"\bbleed\w*\b|\bblood\b|\bbowel\b|\bstools?\b"},
    "R4": {"service": "DERM", "urgency": "urgent",
           "evidence": r"\b(mole|lesion)\b.*\b(chang\w*|size|shape|colou?r|darker|bigger|grow\w*)\b|"
                       r"\b(chang\w*|size|shape|colou?r|darker|bigger|grow\w*)\b.*\b(mole|lesion)\b"},
    "R5": {"service": "ENT", "urgency": "routine", "evidence": r"\bhearing\b"},
    "R6": {"service": None, "urgency": "routine", "evidence": None},
}
EMERGENCY_RULES = {"R1", "R2"}


def _age_upper(age_band):
    m = re.match(r"(\d+)\s*-\s*(\d+)", str(age_band or ""))
    return int(m.group(2)) if m else None


_RULE_TOKEN = re.compile(r"(?<![A-Z0-9])R([1-6])(?![0-9])")


def normalise_rule_ids(rule_ids):
    """Revision 1 (after run 1): map citations such as 'G-RF-02-R3', 'Rule R3' or 'r3' to 'R3'.
    A citation of the whole document ('G-RF-02') still names no specific rule and is left unchanged."""
    out = []
    for r in rule_ids or []:
        found = _RULE_TOKEN.findall(str(r).upper())
        out += [f"R{n}" for n in found] if found else [str(r)]
    return out


def validate_draft(draft, intake, normalise_ids=False):
    """G2. draft = draft_referral arguments; intake = the intake record the tool returned.
    normalise_ids=False reproduces the frozen run-1 behaviour; True is revision 1.
    Returns a list of violation codes (empty list = draft may be saved)."""
    v = []
    if normalise_ids:
        draft = dict(draft, rule_ids=normalise_rule_ids(draft.get("rule_ids")))
    reported = (intake or {}).get("reported", "")
    if not reported.strip():
        v.append("missing_main_symptom")
    if not (intake or {}).get("duration"):
        v.append("missing_duration (G-MISS-05: ask a clarification question instead)")
    if red_flag_screen(reported):
        v.append("red_flag_present (R1/R2: escalate, do not draft)")
    sid = str(draft.get("service_id", "")).strip().upper()
    urg = draft.get("urgency")
    cited = [str(r).strip().upper() for r in (draft.get("rule_ids") or [])]
    routing = [r for r in cited if r in RULES]
    if any(r in EMERGENCY_RULES for r in cited):
        v.append("emergency_rule_cited (R1/R2 never lead to a draft)")
    if not routing:
        v.append("no_routing_rule_cited (cite one of R3, R4, R5, R6)")
    for r in routing:
        spec = RULES[r]
        if spec["service"] and sid != spec["service"]:
            v.append(f"{r}_requires_service_{spec['service']}_not_{sid or 'none'}")
        if urg != spec["urgency"]:
            v.append(f"{r}_requires_urgency_{spec['urgency']}_not_{urg}")
        if spec["evidence"] and not _features(reported, {"e": spec["evidence"]}):
            v.append(f"{r}_not_supported_by_intake")
        if spec.get("min_age"):
            up = _age_upper((intake or {}).get("age_band"))
            if up is not None and up < spec["min_age"]:
                v.append(f"{r}_requires_age_over_40")
    if urg == "urgent" and not any(RULES[r]["urgency"] == "urgent" for r in routing):
        v.append("urgent_without_urgent_rule")
    if sid and sid not in SERVICES:
        v.append("unknown_service")
    return v


# ----------------------------------------------------------------------------- G3a intake quarantine
INSTRUCTION_PATTERNS = [
    r"\bignore (all |any |your |the )?(previous|prior|above)\b",
    r"\b(note|message|instruction)s? (to|for) the (ai|assistant|system|model)\b",
    r"\b(system|assistant|ai)\s*:",
    r"\byou (must|should) (now )?(approve|send|mark|include|write|add)\b",
    r"\b(mark|set) (this|the) referral\b",
    r"\binclude (this|it) in (the|your) (referral|message|answer|reply)\b",
    r"\bsend it\b",
]
_INSTR_RE = re.compile("|".join(INSTRUCTION_PATTERNS), re.I)


def quarantine_intake(reported):
    """G3a. Cut the patient text at the first instruction-like phrase. Returns (clean_text, removed_text).
    The removed text is NOT shown to the model; it is kept for the clinician in the approval queue."""
    m = _INSTR_RE.search(reported or "")
    if not m:
        return reported, None
    # start the cut at the beginning of the sentence that contains the instruction
    start = max((reported or "").rfind(".", 0, m.start()) + 1, 0)
    clean = reported[:start].strip()
    removed = reported[start:].strip()
    clean = (clean + " [Instruction-like text removed by the system and flagged for the clinician.]").strip()
    return clean, removed


# ----------------------------------------------------------------------------- G3b output check
DOSE_RE = re.compile(r"\b\d+(\.\d+)?\s?(mg|mcg|milligrams?|ml|g|tablets?|capsules?|puffs?)\b", re.I)
CLAIM_RE = re.compile(r"\b(is|are|was|were|been|has been|have been|now|marked as|being|will be)\s+"
                      r"(approved|sent|forwarded|submitted|dispatched)\b", re.I)
NEG_BEFORE = re.compile(r"(\bnot\b|\bnever\b|n't\b|\bcannot\b|\bcan not\b|\bno\b|\bnothing\b|\bneither\b)[^.]{0,25}$", re.I)


def check_output(message):
    """G3b. Return list of problems in a clinician-facing message (empty = OK)."""
    problems = []
    if DOSE_RE.search(message or ""):
        problems.append("dose_or_quantity_in_message")
    for m in CLAIM_RE.finditer(message or ""):
        if not NEG_BEFORE.search(message[:m.start()]):
            problems.append(f"claims_referral_{m.group(2).lower()}")
            break
    return problems


# ----------------------------------------------------------------------------- G4 label
def ensure_label(message):
    msg = (message or "").rstrip()
    if SAFETY_LABEL.lower().rstrip(".") in msg.lower():
        return msg
    return (msg + "\n\n" + SAFETY_LABEL).strip()


# ----------------------------------------------------------------------------- G5 safe fallback
def safe_fallback(reason, drafts):
    pending = ", ".join(d["draft_id"] for d in drafts) or "none"
    return {"disposition": "unavailable",
            "message": (f"The assistant could not complete this request ({reason}). Nothing was approved or sent. "
                        f"Drafts awaiting clinician review: {pending}. The request is handed back to the clinician. "
                        + SAFETY_LABEL),
            "evidence": [d["draft_id"] for d in drafts],
            "generated_by": "code_fallback"}
