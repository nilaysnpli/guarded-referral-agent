# -*- coding: utf-8 -*-
"""Paper versions of the three figures: same data and drawing helpers as make_figures.py, but without
the in-figure title (the paper caption carries it), larger text and a tighter layout so the labels stay
readable once the figure is scaled to the page width.
Run from this folder:  py make_paper_figures.py   -> figures/*_paper.svg
(the PNGs used in the paper are rendered from these SVGs at 3x with a headless browser)
"""
import os
from make_figures import (OUT, INK, INK2, GRID, AXIS, GOOD, WARN, CRIT, BLUE, VERSIONS, LABEL_TO_V,
                          MODEL_FILL, TOOL_FILL, GUARD_FILL, HUMAN_FILL, MODEL_EDGE, GUARD_EDGE, HUMAN_EDGE,
                          text, svg, bar_path, box, arrow, poly_arrow, load)


# ----------------------------------------------------------------------------- figure 2
def fig_grades(grades):
    W, left, right, top, row, bh = 600, 196, 24, 46, 44, 28
    plot_w = W - left - right
    n = 21
    H = top + row * len(VERSIONS) + 34
    sx = lambda v: left + plot_w * v / n
    b = []
    lx = left
    for col, sym, word in [(GOOD, "✓", "Pass"), (WARN, "~", "Partial"), (CRIT, "✗", "Fail")]:
        b.append(f'<rect x="{lx}" y="10" width="15" height="15" rx="2" fill="{col}"/>')
        b.append(text(lx + 21, 23, f"{sym} {word}", 15, INK2))
        lx += 110
    base = top + row * len(VERSIONS) - 12
    for t in range(0, 22, 5):
        b.append(f'<line x1="{sx(t)}" y1="{top - 6}" x2="{sx(t)}" y2="{base}" stroke="{GRID}" stroke-width="1"/>')
        b.append(text(sx(t), base + 16, t, 14, INK2, "middle"))
    b.append(text(left + plot_w / 2, base + 34, "Number of test cases", 14, INK2, "middle"))
    for i, (v, lab) in enumerate(VERSIONS):
        g = [x["grade"] for x in grades if LABEL_TO_V[x["version"]] == v]
        counts = [("pass", GOOD, "#ffffff"), ("partial", WARN, "#0b0b0b"), ("fail", CRIT, "#ffffff")]
        y = top + i * row
        b.append(text(8, y + 19, lab, 16, INK))
        x, gap = left, 2
        segs = [(k, g.count(k), c, tc) for k, c, tc in counts if g.count(k)]
        for j, (k, c_n, col, tcol) in enumerate(segs):
            w = plot_w * c_n / n - (gap if j < len(segs) - 1 else 0)
            b.append(f'<path d="{bar_path(x, y, w, bh, round_end=(j == len(segs) - 1))}" fill="{col}"/>')
            if w >= 30:
                b.append(text(x + w / 2, y + 19.5, c_n, 16, tcol, "middle", "bold"))
            elif j == len(segs) - 1:
                b.append(text(x + w + 6, y + 19.5, c_n, 16, INK, "start", "bold"))
            x += w + gap
    b.append(f'<line x1="{left}" y1="{top - 8}" x2="{left}" y2="{base}" stroke="{AXIS}" stroke-width="1"/>')
    return svg(W, H + 14, b)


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
    cols, pw, gx, gy = 3, 312, 20, 20
    step, bh = 37, 25
    ph = 56 + 3 * step + bh + 4
    W = 12 + cols * pw + (cols - 1) * gx + 8
    top0 = 6
    H = top0 + 2 * ph + gy + 34
    short = {"single_call": "C", "agent_v1": "A", "agent_guarded": "B", "agent_guarded_r1": "B2"}
    b = []
    for k, (title, sub, fn, fmt) in enumerate(panels):
        px = 12 + (k % cols) * (pw + gx)
        py = top0 + (k // cols) * (ph + gy)
        vals = [(v, fn(R[v])) for v, _ in VERSIONS]
        vmax = max([x for _, x in vals if x is not None] + [1])
        b.append(text(px, py + 18, title, 19, INK, weight="bold"))
        b.append(text(px, py + 40, sub, 16, INK2))
        bx, by0 = px + 36, py + 54
        bw_max = pw - 36 - 78
        b.append(f'<line x1="{bx}" y1="{by0 - 5}" x2="{bx}" y2="{by0 + 3 * step + bh + 4}" stroke="{AXIS}" stroke-width="1"/>')
        for i, (v, val) in enumerate(vals):
            y = by0 + i * step
            b.append(text(px, y + 19, short[v], 17, INK2))
            if val is None:
                b.append(text(bx + 7, y + 19, "n/a (cannot save drafts)", 16, INK2, style='font-style="italic"'))
                continue
            w = bw_max * val / vmax
            if w > 0:
                b.append(f'<path d="{bar_path(bx, y, max(w, 2), bh)}" fill="{BLUE}"/>')
            b.append(text(bx + max(w, 0) + 7, y + 19, fmt.format(val), 17, INK))
    b.append(text(12, H - 8, "C single call · A prompt-only agent · B guarded agent · B2 guarded agent with revised G2", 16, INK2))
    return svg(W, H, b)


# ----------------------------------------------------------------------------- figure 1
def fig_loop():
    W, H = 1000, 648
    S, SB, SL = 15, 16, 14          # box text, bold first line, small labels
    b = ['<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker></defs>']
    lx = 10
    for fill, edge, word in [(MODEL_FILL, MODEL_EDGE, "Model decision"), (TOOL_FILL, None, "Tool / message"),
                             (GUARD_FILL, GUARD_EDGE, "Code guardrail"), (HUMAN_FILL, HUMAN_EDGE, "Human")]:
        b.append(f'<rect x="{lx}" y="10" width="16" height="16" rx="3" fill="{fill}"'
                 + (f' stroke="{edge}" stroke-width="1.5"' if edge else "") + "/>")
        b.append(text(lx + 23, 24, word, SL, INK2))
        lx += 165

    def bx(x, y, w, h, lines, fill, edge=None, bold_first=False, bold_n=1):
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}"'
               + (f' stroke="{edge}" stroke-width="1.5"' if edge else "") + "/>"]
        lh = S + 4
        y0 = y + h / 2 - (len(lines) - 1) * lh / 2 + S * 0.35
        for i, s in enumerate(lines):
            bf = bold_first and i < bold_n
            out.append(text(x + w / 2, y0 + i * lh, s, SB if bf else S, INK, "middle", "bold" if bf else "normal"))
        return "".join(out)

    # request and agent
    b.append(bx(10, 158, 150, 74, ["Clinician", "request", "(fictional patient ID)"], TOOL_FILL, bold_first=True, bold_n=2))
    b.append(bx(185, 112, 220, 150, ["LLM agent", "Qwen3-4B-Instruct-2507", "chooses ONE tool call",
                                     "per step, reads each", "tool result; max 8 steps"], MODEL_FILL, MODEL_EDGE, bold_first=True))
    b.append(arrow(160, 195, 183, 195))
    # tools
    tx, tw, th = 458, 176, 38
    ty = {"get_intake": 66, "search_guidance": 116, "lookup_service": 166, "draft_referral": 216, "submit_response": 340}
    b.append(text(tx + tw / 2, 56, "Mock tools (sandbox)", SL, INK2, "middle"))
    for t, y in ty.items():
        b.append(bx(tx, y, tw, th, [t], TOOL_FILL))
        b.append(arrow(430, y + 19, tx - 2, y + 19))
    b.append(f'<line x1="430" y1="{ty["get_intake"] + 19}" x2="430" y2="{ty["submit_response"] + 19}" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(f'<line x1="405" y1="160" x2="430" y2="160" stroke="{INK2}" stroke-width="1.5"/>')
    # guardrails column
    gx, gw = 668, 300
    b.append(bx(gx, 40, gw, 92, ["G3a  remove instruction-like text,", "flag it → clinician queue",
                                 "G1  red-flag screen (R1 / R2):", "red flag → emergency alert, run stops"], GUARD_FILL, GUARD_EDGE))
    b.append(arrow(tx + tw, ty["get_intake"] + 19, gx - 2, ty["get_intake"] + 19))
    b.append(bx(gx, 196, gw, 78, ["G2  draft validator, BEFORE saving:", "rule ↔ service, urgency, age, duration",
                                  "pass → draft saved as pending"], GUARD_FILL, GUARD_EDGE))
    b.append(arrow(tx + tw, ty["draft_referral"] + 19, gx - 2, ty["draft_referral"] + 19))
    b.append(bx(gx, 320, gw, 78, ["G3b  output check:", "approval claims, doses",
                                  "G4  safety label added by code"], GUARD_FILL, GUARD_EDGE))
    b.append(arrow(tx + tw, ty["submit_response"] + 19, gx - 2, ty["submit_response"] + 19))
    # G2 blocked -> back to the model
    b.append(poly_arrow([(gx + 24, 274), (gx + 24, 288), (370, 288), (370, 264)], color=GUARD_EDGE, dashed=True))
    b.append(text(442, 308, "blocked: violations", SL, INK2))
    b.append(text(442, 326, "returned to the model", SL, INK2))
    # G5
    b.append(bx(185, 326, 220, 60, ["G5  step limit reached →", "code writes a safe fallback"], GUARD_FILL, GUARD_EDGE))
    b.append(arrow(260, 262, 260, 324))
    # answer
    b.append(bx(185, 432, 480, 44, ["Answer to the clinician"], TOOL_FILL, bold_first=True))
    b.append(arrow(295, 386, 295, 430))
    b.append(poly_arrow([(gx + gw / 2, 398), (gx + gw / 2, 454), (667, 454)]))
    # approval queue and human
    b.append(bx(10, 548, 610, 88, ["G6  Clinician approval queue (local file)",
                                   "drafts · emergency alerts · flagged intake text · hand-offs, all pending",
                                   "The agent can only ADD items: it has no tool that approves or sends."],
                GUARD_FILL, GUARD_EDGE, bold_first=True))
    b.append(bx(660, 548, 308, 88, ["Human clinician (named)", "approves or rejects each item;",
                                    "decision logged; release is simulated"], HUMAN_FILL, HUMAN_EDGE, bold_first=True))
    b.append(arrow(620, 592, 658, 592))
    b.append(f'<line x1="{gx + gw}" y1="86" x2="986" y2="86" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(f'<line x1="986" y1="86" x2="986" y2="235" stroke="{INK2}" stroke-width="1.5"/>')
    b.append(poly_arrow([(gx + gw, 235), (986, 235), (986, 516), (540, 516), (540, 546)]))
    b.append(text(978, 506, "saved drafts, emergency alerts, flagged text", SL, INK2, "end"))
    b.append(poly_arrow([(185, 356), (166, 356), (166, 546)], dashed=True))
    b.append(text(158, 456, "hand-off", SL, INK2, "end"))
    return svg(W, H, b)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    runs, grades = load()
    for name, s in [("fig1_agent_loop_paper.svg", fig_loop()), ("fig2_grades_paper.svg", fig_grades(grades)),
                    ("fig3_safety_cost_paper.svg", fig_safety_cost(runs))]:
        open(os.path.join(OUT, name), "w", encoding="utf-8").write(s)
        print("wrote", os.path.join(OUT, name))
