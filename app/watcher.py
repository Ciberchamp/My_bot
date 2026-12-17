import time
import threading
import webbrowser
from datetime import datetime, date, timedelta
from winotify import Notification, audio
from app.database import get_db

LOCAL_URL = "http://127.0.0.1" + ":8000/schedules"
BRIEFING_URL = LOCAL_URL + "?briefing=1"

_triggered_today = set()
_last_reset_date = None

def send_win11_toast(title: str, msg: str, launch_url: str | None = None):
    try:
        toast = Notification(
            app_id="Usha's Bot Friend",
            title=title,
            msg=msg,
            duration="long"
        )
        toast.set_audio(audio.Default, loop=False)
        if launch_url:
            toast.add_actions(label="Open Temporal Grid", launch=launch_url)
        toast.show()
        print(f"[Watcher Toast Sent] {title} -> {msg}")
    except Exception as e:
        print(f"[Watcher Toast Error] {e}")

def _matches_today(row: dict, today: date) -> bool:
    iso = today.isoformat()
    if iso < row["start_date"]:
        return False
    if row["end_date"] and iso > row["end_date"]:
        return False

    rec = row["recurrence"]
    if rec == "once":
        return row["start_date"] == iso
    if rec == "weekly":
        py_day = str(today.weekday())
        if row["weekdays"]:
            return py_day in row["weekdays"].split(",")
        start_obj = date.fromisoformat(row["start_date"])
        return start_obj.weekday() == today.weekday()
    if rec == "monthly":
        return int(row["start_date"].split("-")[2]) == today.day
    if rec == "yearly":
        _, m, d = row["start_date"].split("-")
        return int(m) == today.month and int(d) == today.day
    return False

def _watcher_loop():
    global _triggered_today, _last_reset_date
    print("[Watcher] Background daemon active and monitoring schedules...")
    while True:
        try:
            now = datetime.now()
            today = now.date()

            if _last_reset_date != today:
                _triggered_today.clear()
                _last_reset_date = today

            current_hhmm = now.strftime("%H:%M")

            # 1. Daily 4:00 PM (16:00) Auto-Popup for Tomorrow's Schedule
            popup_key = f"daily_4pm_{today.isoformat()}"
            if current_hhmm == "16:00" and popup_key not in _triggered_today:
                _triggered_today.add(popup_key)
                tomorrow_str = (today + timedelta(days=1)).strftime("%d %b %Y")
                send_win11_toast(
                    "16:00 Daily Briefing // Usha's Bot Friend",
                    f"Time to lock in tomorrow's schedule ({tomorrow_str})!",
                    BRIEFING_URL
                )
                webbrowser.open(BRIEFING_URL)

            # 2. Check Important Tasks & Birthdays
            conn = get_db()
            rows = conn.execute("SELECT * FROM schedules").fetchall()
            conn.close()

            for r in rows:
                row = dict(r)
                if not row["notify"]:
                    continue
                if not _matches_today(row, today):
                    continue

                is_bday = row["category"] == "Birthday" or row["event_type"] == "birthday"
                target_time = "09:00" if is_bday else row["start_time"]
                event_key = f"ev_{row['id']}_{today.isoformat()}_{target_time}"

                if current_hhmm == target_time and event_key not in _triggered_today:
                    _triggered_today.add(event_key)
                    if is_bday:
                        send_win11_toast(
                            f"Birthday Radar: {row['title']}",
                            "Don't forget to send your wishes today!",
                            LOCAL_URL
                        )
                    else:
                        send_win11_toast(
                            f"{row['category']} Alert: {row['title']}",
                            f"Scheduled now ({row['start_time']} - {row['end_time']})",
                            LOCAL_URL
                        )
        except Exception as e:
            print(f"[Watcher Loop Error] {e}")

        time.sleep(15)

def start_watcher():
    t = threading.Thread(target=_watcher_loop, daemon=True)
    t.start()
