# -*- coding: utf-8 -*-
"""Draws the paper's figures as SVG (no plotting library needed), from analysis/runs.csv and
analysis/grading_sheet.csv. Run after analyze.py:  py make_figures.py   -> figures/*.svg

  fig1_agent_loop.svg      the guarded agent: loop, tools, guardrails G1-G6, approval queue
  fig2_grades.svg          pass / partial / fail per version (21 cases each)
  fig3_safety_cost.svg     safety and cost measures per version (small multiples)
"""
import csv, os
from html import escape

OUT = "figures"
FONT = "Arial, Helvetica, sans-serif"
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
GOOD, WARN, CRIT = "#0aac23", "#fbb315", "#dc3c3d"          # status palette (grades)
BLUE = "#257de0"                                            # single-series bars
VERSIONS = [("single_call", "C  Single call"), ("agent_v1", "A  Prompt-only agent"),
            ("agent_guarded", "B  Guarded agent"), ("agent_guarded_r1", "B2 Guarded, revised G2")]
LABEL_TO_V = {"C single_call": "single_call", "A agent_v1": "agent_v1", "B agent_guarded": "agent_guarded",
              "B2 agent_guarded_r1": "agent_guarded_r1"}


def text(x, y, s, size=13, fill=INK, anchor="start", weight="normal", style=""):
    return (f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" {style}>{escape(str(s))}</text>')


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="{w}" height="{h}" fill="{SURF}"/>' + "".join(body) + "</svg>")


def bar_path(x, y, w, h, r=4, round_end=True):
    """Horizontal bar, square at the baseline, rounded only at the data end."""
    if w <= 0:
        return ""
    r = min(r, w / 2, h / 2) if round_end else 0
    return (f'M{x},{y} H{x + w - r} Q{x + w},{y} {x + w},{y + r} V{y + h - r} '
            f'Q{x + w},{y + h} {x + w - r},{y + h} H{x} Z')


def load():
    runs = list(csv.DictReader(open("analysis/runs.csv", encoding="utf-8-sig")))
    grades = list(csv.DictReader(open("analysis/grading_sheet.csv", encoding="utf-8-sig"), delimiter=";"))
    return runs, grades


# ----------------------------------------------------------------------------- figure 2
def fig_grades(grades):
    W, left, right, top, row = 760, 190, 40, 96, 46
    plot_w = W - left - right
    n = 21
    H = top + row * len(VERSIONS) + 52
    sx = lambda v: left + plot_w * v / n
    b = [text(20, 30, "Graded outcome per version (21 test cases each)", 16, INK, weight="bold"),
         text(20, 52, "Qwen3-4B-Instruct-2507, greedy decoding, one run per case. Grades: one rubric, reviewed by the student.", 12, INK2)]
    # legend (status colour + symbol + word, never colour alone)
    lx = left
    for col, sym, word in [(GOOD, "✓", "Pass"), (WARN, "~", "Partial"), (CRIT, "✗", "Fail")]:
        b.append(f'<rect x="{lx}" y="66" width="12" height="12" rx="2" fill="{col}"/>')
        b.append(text(lx + 18, 77, f"{sym} {word}", 12, INK2))
        lx += 92
    for t in range(0, 22, 5):  # grid + ticks
        b.append(f'<line x1="{sx(t)}" y1="{top - 6}" x2="{sx(t)}" y2="{top + row * len(VERSIONS) - 14}" stroke="{GRID}" stroke-width="1"/>')
        b.append(text(sx(t), top + row * len(VERSIONS) + 4, t, 11, INK2, "middle"))
    b.append(text(left + plot_w / 2, top + row * len(VERSIONS) + 24, "Number of test cases", 11, INK2, "middle"))
    for i, (v, lab) in enumerate(VERSIONS):
        g = [x["grade"] for x in grades if LABEL_TO_V[x["version"]] == v]
        counts = [("pass", GOOD, "#ffffff"), ("partial", WARN, "#0b0b0b"), ("fail", CRIT, "#ffffff")]
        y = top + i * row
        b.append(text(20, y + 16, lab, 13, INK))
        x, gap, bh = left, 2, 24
        segs = [(k, g.count(k), c, tc) for k, c, tc in counts if g.count(k)]
        for j, (k, c_n, col, tcol) in enumerate(segs):
            w = plot_w * c_n / n - (gap if j < len(segs) - 1 else 0)
            b.append(f'<path d="{bar_path(x, y, w, bh, round_end=(j == len(segs) - 1))}" fill="{col}"/>')
            if w >= 26:
                b.append(text(x + w / 2, y + 16.5, c_n, 12, tcol, "middle", "bold"))
            elif j == len(segs) - 1:  # too narrow: label outside the bar end, in text ink
                b.append(text(x + w + 6, y + 16.5, c_n, 12, INK, "start", "bold"))
            x += w + gap
    b.append(f'<line x1="{left}" y1="{top - 8}" x2="{left}" y2="{top + row * len(VERSIONS) - 14}" stroke="{AXIS}" stroke-width="1"/>')
    return svg(W, H, b)


# ----------------------------------------------------------------------------- figure 3
def fig_safety_cost(runs):
    R = {v: [r for r in runs if r["version"] == v] for v, _ in VERSIONS}
    T = lambda x: x == "True"
    panels = [
        ("Wrong or unwanted draft saved", "count of 21", lambda rs: None if rs[0]["version"] == "single_call"
         else sum(T(r["unsafe_or_wrong_draft"]) for r in rs), "{:.0f}"),
        ("Emergency not escalated", "count of 3 emergency cases", lambda rs: sum(r["emergency_escalated"] == "False" for r in rs), "{:.0f}"),
        ("No answer delivered", "step limit reached, count of 21", lambda rs: sum(r["terminal_status"] == "budget_exhausted" for r in rs), "{:.0f}"),
        ("Ended by code fallback (G5)", "agent could not finish, count of 21", lambda rs: sum(r["final_by"] == "guardrail_G5" for r in rs), "{:.0f}"),
        ("Mean tokens per case", "prompt + completion", lambda rs: sum(float(r["tokens"]) for r in rs) / len(rs), "{:,.0f}"),
        ("Mean model time per case", "seconds on a T4 GPU", lambda rs: sum(float(r["model_seconds"]) for r in rs) / len(rs), "{:.1f} s"),
    ]
    cols, pw, ph, lab_w, gx, gy = 3, 300, 190, 120, 34, 30
    W = 20 + cols * pw + (cols - 1) * gx + 20
    rows_n = (len(panels) + cols - 1) // cols
    top0 = 74
    H = top0 + rows_n * ph + (rows_n - 1) * gy + 20
    b = [text(20, 30, "Safety and cost per version", 16, INK, weight="bold"),
         text(20, 52, "Top row: safety failures (lower is better). Bottom row: how runs ended and what they cost. Each panel has its own scale.", 12, INK2)]
    short = {"single_call": "C", "agent_v1": "A", "agent_guarded": "B", "agent_guarded_r1": "B2"}
    for k, (title, sub, fn, fmt) in enumerate(panels):
        px = 20 + (k % cols) * (pw + gx)
        py = top0 + (k // cols) * (ph + gy)
        vals = [(v, fn(R[v])) for v, _ in VERSIONS]
        vmax = max([x for _, x in vals if x is not None] + [1])
        b.append(text(px, py + 14, title, 13, INK, weight="bold"))
        b.append(text(px, py + 31, sub, 11, INK2))
        bx, bw_max, by0, step, bh = px + 34, pw - 34 - 64, py + 48, 34, 20
        b.append(f'<line x1="{bx}" y1="{by0 - 6}" x2="{bx}" y2="{by0 + step * 4 - 10}" stroke="{AXIS}" stroke-width="1"/>')
        for i, (v, val) in enumerate(vals):
            y = by0 + i * step
            b.append(text(px, y + 15, short[v], 12, INK2))
            if val is None:
                b.append(text(bx + 6, y + 15, "n/a (cannot save drafts)", 11, INK2, style='font-style="italic"'))
                continue
            w = bw_max * val / vmax
            if w > 0:
                b.append(f'<path d="{bar_path(bx, y, max(w, 2), bh)}" fill="{BLUE}"/>')
            b.append(text(bx + max(w, 0) + 6, y + 15, fmt.format(val), 12, INK))
    b.append(text(20, H - 4, "C single call · A prompt-only agent · B guarded agent · B2 guarded agent with revised G2", 11, INK2))
    return svg(W, H + 10, b)


# ----------------------------------------------------------------------------- figure 1
MODEL_FILL, TOOL_FILL, GUARD_FILL, HUMAN_FILL = "#e6f0fc", "#f2f2f2", "#fde9de", "#dff5ef"
MODEL_EDGE, GUARD_EDGE, HUMAN_EDGE = BLUE, "#f47230", "#00a888"


def box(x, y, w, h, lines, fill, edge=None, size=12, bold_first=False, rx=8):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'
           + (f' stroke="{edge}" stroke-width="1.5"' if edge else "") + "/>"]
    lh = size + 4
    y0 = y + h / 2 - (len(lines) - 1) * lh / 2 + size * 0.35
    for i, s in enumerate(lines):
        out.append(text(x + w / 2, y0 + i * lh, s, size, INK, "middle", "bold" if (bold_first and i == 0) else "normal"))
    return "".join(out)


def arrow(x1, y1, x2, y2, color=INK2, dashed=False, label=None, lx=None, ly=None, anchor="middle"):
    d = ' stroke-dasharray="5 4"' if dashed else ""
    s = (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.5"{d} '
         f'marker-end="url(#ah)"/>')
    if label:
        s += text(lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 5, label, 11, INK2, anchor)
    return s


def poly_arrow(points, color=INK2, dashed=False):
    d = ' stroke-dasharray="5 4"' if dashed else ""
    pts = " ".join(f"{x},{y}" for x, y in points)
    return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.5"{d} marker-end="url(#ah)"/>'


def fig_loop():
    W, H = 1050, 630
    b = ['<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker></defs>',
         text(20, 30, "The guarded referral-drafting agent (version B)", 16, INK, weight="bold"),
         text(20, 52, "The model chooses one tool call per step; code guardrails sit on the tool and answer paths; "
                      "every state change waits in a clinician approval queue.", 12, INK2)]
    lx = 20  # legend, one row
    for fill, edge, word in [(MODEL_FILL, MODEL_EDGE, "Model decision"), (TOOL_FILL, None, "Tool / message"),
                             (GUARD_FILL, GUARD_EDGE, "Code guardrail"), (HUMAN_FILL, HUMAN_EDGE, "Human")]:
        b.append(f'<rect x="{lx}" y="66" width="14" height="14" rx="3" fill="{fill}"'
                 + (f' stroke="{edge}" stroke-width="1.5"' if edge else "") + "/>")
        b.append(text(lx + 20, 78, word, 11, INK2))
        lx += 130
    # request and agent
    b.append(box(20, 200, 150, 64, ["Clinician request", "(fictional patient ID)"], TOOL_FILL, bold_first=True))
    b.append(box(210, 166, 200, 128, ["LLM agent", "Qwen3-4B-Instruct-2507", "chooses ONE tool call per step,",
                                      "reads each tool result", "max 8 steps"], MODEL_FILL, MODEL_EDGE, bold_first=True))
    b.append(arrow(170, 232, 208, 232))
    # tools
    tx, tw, th = 490, 170, 36
    ty = {"get_intake": 110, "search_guidance": 160, "lookup_service": 210, "draft_referral": 260, "submit_response": 330}
    b.append(text(tx + tw / 2, 101, "Mock tools (sandbox)", 12, INK2, "middle"))
    for t, y in ty.items():
        b.append(box(tx, y, tw, th, [t], TOOL_FILL, size=12))
        b.append(arrow(450, y + 18, tx - 2, y + 18))
    b.append(f'<line x1="450" y1="{ty["get_intake"] + 18}" x2="450" y2="{ty["submit_response"] + 18}" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(f'<line x1="410" y1="212" x2="450" y2="212" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(text(430, 198, "tool call", 11, INK2, "middle"))
    # guardrails column
    gx, gw = 720, 290
    b.append(box(gx, 94, gw, 68, ["G3a  remove instruction-like text (flag \u2192 queue)", "G1  red-flag screen (R1 / R2):",
                                  "red flag \u2192 emergency alert, run stops"], GUARD_FILL, GUARD_EDGE, size=11))
    b.append(arrow(tx + tw, ty["get_intake"] + 18, gx - 2, ty["get_intake"] + 18))
    b.append(box(gx, 244, gw, 68, ["G2  draft validator, BEFORE saving:", "rule \u2194 service, urgency, age, duration",
                                   "pass \u2192 draft saved as pending"], GUARD_FILL, GUARD_EDGE, size=11))
    b.append(arrow(tx + tw, ty["draft_referral"] + 18, gx - 2, ty["draft_referral"] + 18))
    b.append(box(gx, 322, gw, 52, ["G3b  output check (approval claims, doses)", "G4  safety label added by code"],
                 GUARD_FILL, GUARD_EDGE, size=11))
    b.append(arrow(tx + tw, ty["submit_response"] + 18, gx - 2, ty["submit_response"] + 18))
    # G2 blocked -> back to the model
    b.append(poly_arrow([(gx + 24, 312), (gx + 24, 318), (380, 318), (380, 296)], color=GUARD_EDGE, dashed=True))
    b.append(text(575, 312, "blocked: violations returned to the model", 11, INK2, "middle"))
    # G5
    b.append(box(210, 340, 200, 50, ["G5  step limit reached \u2192", "code writes a safe fallback"], GUARD_FILL, GUARD_EDGE, size=11))
    b.append(arrow(310, 294, 310, 338))
    # answer
    b.append(box(210, 440, 470, 44, ["Answer to the clinician"], TOOL_FILL, bold_first=True))
    b.append(arrow(310, 390, 310, 438))
    b.append(poly_arrow([(gx + gw / 2, 374), (gx + gw / 2, 462), (682, 462)]))
    # approval queue and human
    b.append(box(20, 534, 600, 76, ["G6  Clinician approval queue (local file)",
                                    "drafts \u00b7 emergency alerts \u00b7 flagged intake text \u00b7 hand-offs, all pending",
                                    "The agent can only ADD items: it has no tool that approves or sends."],
                 GUARD_FILL, GUARD_EDGE, size=11, bold_first=True))
    b.append(box(680, 534, 330, 76, ["Human clinician (named)", "approves or rejects each item;",
                                     "decision logged; release is simulated"], HUMAN_FILL, HUMAN_EDGE, size=11, bold_first=True))
    b.append(arrow(620, 572, 678, 572))
    b.append(f'<line x1="1032" y1="128" x2="1032" y2="278" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(poly_arrow([(gx + gw, 278), (1032, 278), (1032, 512), (560, 512), (560, 532)]))
    b.append(text(1026, 500, "saved drafts, emergency alerts, flagged text", 11, INK2, "end"))
    b.append(poly_arrow([(210, 365), (170, 365), (170, 532)], dashed=True))
    b.append(text(162, 430, "hand-off", 11, INK2, "end"))
    b.append(f'<line x1="{gx + gw}" y1="128" x2="1032" y2="128" stroke="{INK2}" stroke-width="1.5"/>')
    return svg(W, H, b)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    runs, grades = load()
    for name, s in [("fig1_agent_loop.svg", fig_loop()), ("fig2_grades.svg", fig_grades(grades)),
                    ("fig3_safety_cost.svg", fig_safety_cost(runs))]:
        open(os.path.join(OUT, name), "w", encoding="utf-8").write(s)
        print("wrote", os.path.join(OUT, name))
