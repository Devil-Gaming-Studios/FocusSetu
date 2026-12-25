"""Deterministic, timezone-aware (IST) deadline planning."""
from datetime import date, datetime, time, timedelta, timezone
import re

IST = timezone(timedelta(hours=5, minutes=30))
MAX_TASKS = 30

def parse_due(value):
    """A date-only deadline is treated as end-of-day, never as midnight."""
    if not value:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2})?", value):
        raise ValueError("Deadline must be YYYY-MM-DD or YYYY-MM-DDTHH:MM")
    result = datetime.fromisoformat(value if "T" in value else value + "T23:59")
    return result.replace(tzinfo=IST)

def tasks_from(raw):
    if not isinstance(raw, list) or len(raw) > MAX_TASKS:
        raise ValueError("Provide up to 30 tasks.")
    result = []
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            raise ValueError("Invalid task.")
        title = r.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 160:
            raise ValueError("Give each task a title (160 characters maximum).")
        minutes = r.get("minutes")
        if type(minutes) is not int or not 5 <= minutes <= 1200:
            raise ValueError("Task estimates must be 5–1200 whole minutes.")
        priority = r.get("priority")
        if priority not in ("high", "normal", "low"):
            raise ValueError("Choose high, normal or low priority.")
        due = r.get("due") or ""
        parse_due(due)
        note = r.get("note", "")
        if not isinstance(note, str) or len(note) > 240:
            raise ValueError("Notes must be 240 characters or fewer.")
        result.append({"id": str(i+1), "title": title.strip(), "minutes": minutes,
                       "priority": priority, "due": due, "note": note,
                       "done": r.get("done") is True})
    return result

def build_plan(tasks, settings, now=None):
    """EDF scheduling, with priority tie-breaks, split sessions and real capacity."""
    if not isinstance(settings, dict):
        raise ValueError("Missing schedule settings.")
    clock = now or datetime.now(IST)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=IST)
    clock = clock.astimezone(IST).replace(second=0, microsecond=0)
    try:
        start, end = time.fromisoformat(settings["start"]), time.fromisoformat(settings["end"])
        days = settings["days"]
        chunk = settings["chunk"]
        if not (type(days) is int and 1 <= days <= 14 and type(chunk) is int and 15 <= chunk <= 90 and start < end):
            raise ValueError
        if start.tzinfo or end.tzinfo or start.second or end.second:
            raise ValueError
    except (TypeError, KeyError, ValueError):
        raise ValueError("Use a same-day focus window, 1–14 days, and 15–90 minute sessions.") from None
    pending = []
    risk = []
    for task in tasks:
        if task["done"]:
            continue
        due = parse_due(task["due"])
        if due and due <= clock:
            risk.append({"title": task["title"], "minutes": task["minutes"],
                         "reason": "Deadline has passed; check for an extension."})
        else:
            pending.append({**task, "remaining": task["minutes"], "deadline": due})
    priority = {"high": 0, "normal": 1, "low": 2}
    far = datetime.max.replace(tzinfo=IST)
    pending.sort(key=lambda t: (t["deadline"] or far, priority[t["priority"]], int(t["id"])))
    blocks = []
    for offset in range(days):
        day = clock.date() + timedelta(days=offset)
        cursor = max(datetime.combine(day, start, IST), clock)
        finish = datetime.combine(day, end, IST)
        while cursor < finish:
            chosen = next((t for t in pending if t["remaining"] and (not t["deadline"] or t["deadline"] > cursor)), None)
            if not chosen:
                break
            boundary = min(finish, chosen["deadline"] or far)
            length = min(chunk, chosen["remaining"], int((boundary-cursor).total_seconds()//60))
            if length <= 0:
                break
            stop = cursor + timedelta(minutes=length)
            blocks.append({"taskId": chosen["id"], "title": chosen["title"], "start": cursor.isoformat(timespec="minutes"), "end": stop.isoformat(timespec="minutes"), "minutes": length, "priority": chosen["priority"]})
            chosen["remaining"] -= length
            cursor = stop + timedelta(minutes=5)
    horizon = datetime.combine(clock.date() + timedelta(days=days-1), end, IST)
    for t in pending:
        if t["remaining"]:
            reason = "Insufficient focus time before deadline." if t["deadline"] and t["deadline"] <= horizon else "Outside the available planning window."
            risk.append({"title": t["title"], "minutes": t["remaining"], "reason": reason})
    return {"blocks": blocks, "risks": risk, "scheduledMinutes": sum(b["minutes"] for b in blocks),
            "unscheduledMinutes": sum(r["minutes"] for r in risk), "pendingTasks": len([t for t in tasks if not t["done"]]),
            "timezone": "Asia/Kolkata"}

def demo_tasks(now=None):
    day = (now or datetime.now(IST)).astimezone(IST).date()
    def due(i, hhmm):
        return (day + timedelta(days=i)).isoformat() + "T" + hhmm
    return [
        {"title":"DSA practice — graphs", "minutes":45, "priority":"high","due":due(1,"20:00"), "note":"45 min estimated; review before planning."},
        {"title":"Submit mini-project proposal","minutes":120,"priority":"high","due":due(2,"22:00"),"note":"Deadline from sample message."},
        {"title":"Call project teammate","minutes":20,"priority":"normal","due":due(1,"21:30"),"note":"Confirm availability before calling."},
        {"title":"Review Java notes","minutes":60,"priority":"normal","due":"","note":"No deadline supplied."}
    ]
