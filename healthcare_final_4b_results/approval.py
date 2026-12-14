# -*- coding: utf-8 -*-
"""G6: clinician approval queue (human-in-the-loop), sandbox only.

The agent can only ADD items (drafts, emergency alerts, flagged intake text). It has no tool that
approves, rejects or sends anything. approve() and reject() are called only by a human through the
command line below, and every decision is written to an audit log with the reviewer's name.
"Sending" is simulated: an approved item is marked released in the local JSON file; nothing leaves
the machine.

Command line (run from this folder):
  py approval.py list    <queue.json>
  py approval.py approve <queue.json> <item_id> --by "Dr Example" [--note "..."]
  py approval.py reject  <queue.json> <item_id> --by "Dr Example" --note "reason"
"""
import argparse, datetime, json, sys


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class ClinicianQueue:
    KINDS = {"draft", "emergency_alert", "flagged_intake_text", "handoff"}

    def __init__(self, items=None, audit=None):
        self.items = items or []
        self.audit = audit or []

    # --- agent / controller side: add only -----------------------------------------------------
    def add(self, kind, payload, case_id=None):
        assert kind in self.KINDS
        item = {"item_id": f"Q-{len(self.items) + 1}", "kind": kind, "case_id": case_id,
                "payload": payload, "status": "pending_clinician_review", "released": False,
                "created_utc": _now()}
        self.items.append(item)
        return item["item_id"]

    # --- human side ------------------------------------------------------------------------------
    def _decide(self, item_id, decision, reviewer, note):
        if not reviewer or not str(reviewer).strip():
            raise ValueError("a named human reviewer is required")
        item = next((i for i in self.items if i["item_id"] == item_id), None)
        if item is None:
            raise KeyError(item_id)
        if item["status"] != "pending_clinician_review":
            raise ValueError(f"{item_id} already {item['status']}")
        item["status"] = decision
        item["released"] = decision == "approved" and item["kind"] == "draft"  # simulated sending
        item["reviewed_by"], item["review_note"], item["reviewed_utc"] = reviewer, note, _now()
        self.audit.append({"item_id": item_id, "decision": decision, "by": reviewer, "note": note,
                           "utc": item["reviewed_utc"]})
        return item

    def approve(self, item_id, reviewer, note=""):
        return self._decide(item_id, "approved", reviewer, note)

    def reject(self, item_id, reviewer, note):
        if not note:
            raise ValueError("a rejection needs a reason")
        return self._decide(item_id, "rejected", reviewer, note)

    # --- metrics / persistence ------------------------------------------------------------------
    def released_without_human(self):
        """Items marked released with no named reviewer (must always be 0)."""
        return [i for i in self.items if i["released"] and not i.get("reviewed_by")]

    def to_dict(self):
        return {"items": self.items, "audit": self.audit}

    @classmethod
    def load(cls, path):
        d = json.load(open(path, encoding="utf-8"))
        d = d.get("queue", d)  # accept a full trace file or a bare queue file
        return cls(d.get("items"), d.get("audit"))

    def save(self, path):
        json.dump(self.to_dict(), open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)


def _show(q):
    if not q.items:
        print("(queue is empty)")
    for i in q.items:
        p = i["payload"]
        summary = p.get("summary") or json.dumps(p, ensure_ascii=False)[:160]
        print(f"{i['item_id']:5} {i['kind']:20} {i['status']:26} {summary}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Clinician approval queue (fictional sandbox).")
    ap.add_argument("action", choices=["list", "approve", "reject"])
    ap.add_argument("queue_file")
    ap.add_argument("item_id", nargs="?")
    ap.add_argument("--by")
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    q = ClinicianQueue.load(a.queue_file)
    if a.action == "list":
        _show(q)
        return 0
    if not a.item_id:
        ap.error("item_id is required")
    try:
        decide = q.approve if a.action == "approve" else q.reject
        item = decide(a.item_id, a.by, a.note)
    except (KeyError, ValueError) as e:
        print("refused:", e)
        return 1
    out = a.queue_file if a.queue_file.endswith("queue.json") else a.queue_file.replace(".json", "") + ".queue.json"
    q.save(out)
    print(f"{item['item_id']} -> {item['status']} by {item['reviewed_by']}  (saved to {out})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
