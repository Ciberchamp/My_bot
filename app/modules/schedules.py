import re
from datetime import datetime, date, timedelta
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from app.database import get_db, get_theme

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

def init_schedules_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT DEFAULT 'Research',
            event_type TEXT DEFAULT 'task',
            recurrence TEXT DEFAULT 'once',
            start_date TEXT NOT NULL,
            end_date TEXT,
            weekdays TEXT,
            start_time TEXT DEFAULT '09:00',
            end_time TEXT DEFAULT '10:00',
            notify INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

def _to_24h(h: int, m: int, ap: str | None) -> str:
    if ap:
        ap = ap.lower()
        if ap == "pm" and h < 12:
            h += 12
        elif ap == "am" and h == 12:
            h = 0
    return f"{h % 24:02d}:{m:02d}"

def parse_quick_command(cmd: str):
    notify = 1 if "!notify" in cmd.lower() else 0
    clean = re.sub(r"!notify", "", cmd, flags=re.IGNORECASE).strip()

    is_bday = bool(re.search(r"(#bday|\bbirthday\b|\bbday\b)", clean, re.IGNORECASE))
    clean = re.sub(r"#bday", "", clean, flags=re.IGNORECASE).strip()

    
    category = "Research"
    if re.search(r"\b(class|lecture|lab|exam|viva|syllabus|teach)\b", clean, re.IGNORECASE):
        category = "Teaching"
    elif re.search(r"\b(paper|research|thesis|phd|journal|conference|review)\b", clean, re.IGNORECASE):
        category = "Research"

    for tag, cat in [("#teach", "Teaching"), ("#research", "Research"), ("#personal", "Personal")]:
        if tag in clean.lower():
            category = cat
            clean = re.sub(tag, "", clean, flags=re.IGNORECASE).strip()
    if is_bday:
        category = "Birthday"

    

    # 1. Extract Time Range (e.g., 10am-11am, 2:30 pm - 4 pm) or Single Time (e.g., at 5pm, 14:30)
    has_time = False
    start_time, end_time = "09:00", "10:00"

    range_match = re.search(
        r"\b(?:from\s+|at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:-|to)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
        clean, re.IGNORECASE
    )
    single_time_match = re.search(
        r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b(?:at\s+)(\d{1,2}):(\d{2})\b",
        clean, re.IGNORECASE
    )

    if range_match:
        h1, m1, ap1, h2, m2, ap2 = range_match.groups()
        ap1 = ap1 or ap2
        start_time = _to_24h(int(h1), int(m1 or 0), ap1)
        end_time = _to_24h(int(h2), int(m2 or 0), ap2)
        has_time = True
        clean = clean[:range_match.start()] + clean[range_match.end():]
    elif single_time_match:
        g = single_time_match.groups()
        if g[0] is not None:
            h1, m1, ap1 = int(g[0]), int(g[1] or 0), g[2]
        else:
            h1, m1, ap1 = int(g[3]), int(g[4]), None
        start_time = _to_24h(h1, m1, ap1)
        end_h = (int(start_time.split(":")[0]) + 1) % 24
        end_time = f"{end_h:02d}:{start_time.split(':')[1]}"
        has_time = True
        clean = clean[:single_time_match.start()] + clean[single_time_match.end():]

    # 2. Extract Weekdays (e.g., Mon,Wed)
    day_map = {"mon": "0", "tue": "1", "wed": "2", "thu": "3", "fri": "4", "sat": "5", "sun": "6"}
    found_days = []
    for word in re.findall(r"\b(mon|monday|tue|tuesday|wed|wednesday|thu|thursday|fri|friday|sat|saturday|sun|sunday)\b", clean, re.IGNORECASE):
        found_days.append(day_map[word[:3].lower()])
        clean = re.sub(rf"\b{word}\b,?", "", clean, flags=re.IGNORECASE)

    # 3. Extract Date (today, tomorrow, 22nd dec, dec 22nd, 22 December, 2026-12-22)
    today = date.today()
    has_date = False
    start_date = today.isoformat()

    if re.search(r"\btoday\b", clean, re.IGNORECASE):
        has_date = True
        clean = re.sub(r"\btoday\b", "", clean, flags=re.IGNORECASE)
    elif re.search(r"\btomorrow\b", clean, re.IGNORECASE):
        start_date = (today + timedelta(days=1)).isoformat()
        has_date = True
        clean = re.sub(r"\btomorrow\b", "", clean, flags=re.IGNORECASE)

    months = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
        "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12
    }
    mon_pattern = "|".join(months.keys())

    # Pattern A: "22nd dec" or "22 december"
    d_match_a = re.search(rf"\b(?:on\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({mon_pattern})\b", clean, re.IGNORECASE)
    # Pattern B: "dec 22nd" or "december 22"
    d_match_b = re.search(rf"\b(?:on\s+)?({mon_pattern})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", clean, re.IGNORECASE)
    # Pattern C: "2026-12-22"
    d_match_c = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", clean)

    if d_match_a:
        day_num = int(d_match_a.group(1))
        mon_num = months[d_match_a.group(2).lower()]
        yr = today.year + (1 if date(today.year, mon_num, day_num) < today and is_bday else 0)
        start_date = date(yr, mon_num, day_num).isoformat()
        has_date = True
        clean = clean[:d_match_a.start()] + clean[d_match_a.end():]
    elif d_match_b:
        mon_num = months[d_match_b.group(1).lower()]
        day_num = int(d_match_b.group(2))
        yr = today.year + (1 if date(today.year, mon_num, day_num) < today and is_bday else 0)
        start_date = date(yr, mon_num, day_num).isoformat()
        has_date = True
        clean = clean[:d_match_b.start()] + clean[d_match_b.end():]
    elif d_match_c:
        start_date = d_match_c.group(1)
        has_date = True
        clean = clean[:d_match_c.start()] + clean[d_match_c.end():]

    if found_days and not has_date:
        has_date = True

    # Clean stray prepositions like "on" or "at" left at the end
    title = re.sub(r"\b(on|at|for)\s*$", "", clean, flags=re.IGNORECASE)
    title = re.sub(r"\s+", " ", title).strip(" ,-") or ""

    recurrence = "yearly" if is_bday else ("weekly" if found_days else "once")

    return {
        "title": title,
        "category": category,
        "event_type": "birthday" if is_bday else "task",
        "recurrence": recurrence,
        "start_date": start_date,
        "end_date": None,
        "weekdays": ",".join(sorted(set(found_days))),
        "start_time": start_time,
        "end_time": end_time,
        "notify": 1 if is_bday else notify,
        "has_date": has_date,
        "has_time": has_time
    }

@router.get("/schedules", response_class=HTMLResponse)
async def schedules_page(request: Request):
    theme = get_theme()
    return templates.TemplateResponse(request, "schedules.html", {"theme": theme})

@router.get("/api/schedules")
async def list_schedules():
    conn = get_db()
    rows = conn.execute("SELECT * FROM schedules ORDER BY start_time ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.post("/api/schedules")
async def create_schedule(payload: dict):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO schedules (title, category, event_type, recurrence, start_date, end_date, weekdays, start_time, end_time, notify)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        payload["title"],
        payload.get("category", "Research"),
        payload.get("event_type", "task"),
        payload.get("recurrence", "once"),
        payload["start_date"],
        payload.get("end_date") or None,
        payload.get("weekdays", ""),
        payload.get("start_time", "09:00"),
        payload.get("end_time", "10:00"),
        1 if payload.get("notify") else 0
    ))
    conn.commit()
    conn.close()
    return {"status": "created"}

@router.post("/api/schedules/quick")
async def quick_create_schedule(payload: dict):
    parsed = parse_quick_command(payload.get("command", ""))
    # Require explicit date and time (or confirm via modal if missing/incomplete)
    if not parsed["title"] or not parsed["has_date"] or not parsed["has_time"]:
        return JSONResponse({"status": "needs_confirmation", "parsed": parsed})
    await create_schedule(parsed)
    return JSONResponse({"status": "created", "parsed": parsed})

@router.delete("/api/schedules/{item_id}")
async def delete_schedule(item_id: int):
    conn = get_db()
    conn.execute("DELETE FROM schedules WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}
