"""
scheduler.py
Business logic on top of db.py: generating available slots, booking,
and cancelling, with plain-English helper messages the agent can speak.
"""

from datetime import datetime, timedelta
import db


def _time_range(start: str, end: str, step_minutes: int):
    """Yield 'HH:MM' strings from start to end (exclusive) in step_minutes increments."""
    fmt = "%H:%M"
    cur = datetime.strptime(start, fmt)
    end_t = datetime.strptime(end, fmt)
    while cur < end_t:
        yield cur.strftime(fmt)
        cur += timedelta(minutes=step_minutes)


def get_available_slots(doctor_id: int, date_str: str):
    """
    Returns (available_list, reason_if_none).
    date_str must be 'YYYY-MM-DD'.
    """
    doctor = db.get_doctor(doctor_id)
    if not doctor:
        return [], "That doctor doesn't exist."

    try:
        day = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return [], "That date didn't look valid."

    weekday_name = day.strftime("%A")
    off_days = [d.strip() for d in doctor["off_days"].split(",") if d.strip()]
    if weekday_name in off_days:
        return [], f"{doctor['name']} is off on {weekday_name}s."

    if day.date() < datetime.now().date():
        return [], "That date is in the past."

    all_slots = list(_time_range(doctor["work_start"], doctor["work_end"], doctor["slot_minutes"]))
    booked = db.get_booked_times(doctor_id, date_str)

    # If the requested date is today, drop slots that have already passed
    if day.date() == datetime.now().date():
        now_str = datetime.now().strftime("%H:%M")
        all_slots = [s for s in all_slots if s > now_str]

    available = [s for s in all_slots if s not in booked]
    if not available:
        return [], f"{doctor['name']} has no open slots on {date_str}."
    return available, None


def book_appointment(doctor_id: int, patient_name: str, date_str: str, time_str: str, phone: str = ""):
    """
    Books if the slot is valid and free. Returns (success, message, appointment_id_or_None).
    """
    available, reason = get_available_slots(doctor_id, date_str)
    if reason and not available:
        # reason might just mean "no slots at all" -- still a hard fail
        return False, reason, None

    if time_str not in available:
        return False, (
            f"{time_str} isn't available. Open slots are: {', '.join(available)}"
        ), None

    appt_id = db.create_appointment(doctor_id, patient_name, date_str, time_str, phone)
    doctor = db.get_doctor(doctor_id)
    return True, (
        f"Booked! {patient_name} with {doctor['name']} on {date_str} at {time_str}. "
        f"Confirmation number {appt_id}."
    ), appt_id


def cancel_appointment(appointment_id: int = None, patient_name: str = None, date_str: str = None):
    """
    Cancel by ID (preferred), or by patient_name (+ optional date) if ID unknown.
    Returns (success, message).
    """
    if appointment_id:
        ok = db.cancel_appointment_by_id(appointment_id)
        if ok:
            return True, f"Appointment {appointment_id} has been cancelled."
        return False, f"I couldn't find an active appointment with number {appointment_id}."

    if patient_name:
        matches = db.find_appointments(patient_name=patient_name, date_str=date_str)
        if not matches:
            return False, "I couldn't find a booked appointment under that name."
        if len(matches) > 1:
            options = "; ".join(
                f"#{m['id']} with {m['doctor_name']} on {m['date']} at {m['time']}" for m in matches
            )
            return False, f"I found more than one appointment: {options}. Please give me the confirmation number."
        m = matches[0]
        db.cancel_appointment_by_id(m["id"])
        return True, f"Cancelled appointment #{m['id']} with {m['doctor_name']} on {m['date']} at {m['time']}."

    return False, "I need either a confirmation number or a patient name to cancel."


def describe_schedule(doctor_id: int, date_str: str):
    """Human-readable rundown of a doctor's day: booked + free slots."""
    doctor = db.get_doctor(doctor_id)
    if not doctor:
        return "That doctor doesn't exist."

    available, reason = get_available_slots(doctor_id, date_str)
    booked_appts = db.find_appointments(doctor_id=doctor_id, date_str=date_str)

    lines = [f"Schedule for {doctor['name']} ({doctor['specialty']}) on {date_str}:"]
    if booked_appts:
        lines.append("Booked:")
        for a in booked_appts:
            lines.append(f"  - {a['time']} with {a['patient_name']} (#{a['id']})")
    else:
        lines.append("No appointments booked yet.")

    if available:
        lines.append(f"Available slots: {', '.join(available)}")
    else:
        lines.append(reason or "No available slots.")

    return "\n".join(lines)
