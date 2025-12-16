from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, date, time, timedelta
import json
import uuid
from typing import List, Dict, Optional

DATE_FMT = "%Y-%m-%d"
TIME_FMT = "%H:%M"
DT_FMT = "%Y-%m-%d %H:%M"


def new_id() -> str:
    return uuid.uuid4().hex[:10]


@dataclass
class Medication:
    med_id: str
    name: str
    dosage: str
    times: List[str]          #
    start_date: str          
    end_date: str             

    def is_active_on(self, d: date) -> bool:
        s = datetime.strptime(self.start_date, DATE_FMT).date()
        e = datetime.strptime(self.end_date, DATE_FMT).date()
        return s <= d <= e


@dataclass
class Reminder:
    reminder_id: str
    med_id: str
    med_name: str
    dosage: str
    date_time: str           
    status: str               
    def dt(self) -> datetime:
        return datetime.strptime(self.date_time, DT_FMT)


class Storage:
    def __init__(self, path: str = "med_reminder_data.json"):
        self.path = path

    def save(self, meds: List[Medication], reminders: List[Reminder]) -> None:
        payload = {
            "medications": [asdict(m) for m in meds],
            "reminders": [asdict(r) for r in reminders],
        }
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def load(self) -> tuple[List[Medication], List[Reminder]]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            meds = [Medication(**m) for m in payload.get("medications", [])]
            reminders = [Reminder(**r) for r in payload.get("reminders", [])]
            return meds, reminders
        except FileNotFoundError:
            return [], []


class ReminderManager:
    def __init__(self, storage: Storage):
        self.storage = storage
        self.medications, self.reminders = self.storage.load()

    def add_medication(self, name: str, dosage: str, times: List[str], start_date: str, end_date: str) -> Medication:
        med = Medication(
            med_id=new_id(),
            name=name,
            dosage=dosage,
            times=times,
            start_date=start_date,
            end_date=end_date
        )
        self.medications.append(med)
        self.storage.save(self.medications, self.reminders)
        return med

    def generate_reminders_for_day(self, d: date) -> List[Reminder]:
        # Create reminders only if they don't already exist
        created = []
        for med in self.medications:
            if not med.is_active_on(d):
                continue
            for t_str in med.times:
                dt_str = f"{d.strftime(DATE_FMT)} {t_str}"
                if self._reminder_exists(med.med_id, dt_str):
                    continue
                r = Reminder(
                    reminder_id=new_id(),
                    med_id=med.med_id,
                    med_name=med.name,
                    dosage=med.dosage,
                    date_time=dt_str,
                    status="Scheduled"
                )
                self.reminders.append(r)
                created.append(r)

        # Sort reminders by time
        self.reminders.sort(key=lambda r: r.dt())
        self.storage.save(self.medications, self.reminders)
        return created

    def get_reminders_for_day(self, d: date) -> List[Reminder]:
        day_str = d.strftime(DATE_FMT)
        todays = [r for r in self.reminders if r.date_time.startswith(day_str)]
        return sorted(todays, key=lambda r: r.dt())

    def mark_status(self, reminder_id: str, status: str) -> bool:
        status = status.capitalize()
        if status not in {"Taken", "Missed"}:
            raise ValueError("Status must be Taken or Missed.")
        for r in self.reminders:
            if r.reminder_id == reminder_id:
                r.status = status
                self.storage.save(self.medications, self.reminders)
                return True
        return False

    def history(self) -> List[Reminder]:
        return sorted(self.reminders, key=lambda r: r.dt())

    def list_medications(self) -> List[Medication]:
        return self.medications[:]

    def _reminder_exists(self, med_id: str, dt_str: str) -> bool:
        return any(r.med_id == med_id and r.date_time == dt_str for r in self.reminders)


def parse_times(times_input: str) -> List[str]:
    """
    Accepts: "09:00,15:00,21:00"
    Returns: ["09:00","15:00","21:00"]
    """
    parts = [p.strip() for p in times_input.split(",") if p.strip()]
    # validate time format
    for p in parts:
        datetime.strptime(p, TIME_FMT)
    return parts


def prompt_date(label: str) -> str:
    while True:
        s = input(f"{label} (YYYY-MM-DD): ").strip()
        try:
            datetime.strptime(s, DATE_FMT)
            return s
        except ValueError:
            print("Invalid date. Example: 2025-12-13")


def menu() -> None:
    manager = ReminderManager(Storage())

    while True:
        print("\n=== Medication Reminder System ===")
        print("1) Add medication")
        print("2) Generate today's reminders")
        print("3) View today's reminders")
        print("4) Mark reminder Taken/Missed")
        print("5) View history")
        print("6) List medications")
        print("0) Exit")

        choice = input("Choose: ").strip()

        if choice == "1":
            name = input("Medication name: ").strip()
            dosage = input("Dosage (e.g., 500mg): ").strip()
            times_input = input("Times (HH:MM separated by commas, e.g., 09:00,15:00): ").strip()
            try:
                times = parse_times(times_input)
            except ValueError:
                print("Invalid time format. Use HH:MM, e.g., 09:00")
                continue

            start_date = prompt_date("Start date")
            end_date = prompt_date("End date")
            if datetime.strptime(end_date, DATE_FMT) < datetime.strptime(start_date, DATE_FMT):
                print("End date must be after start date.")
                continue

            med = manager.add_medication(name, dosage, times, start_date, end_date)
            print(f"Added medication: {med.name} (ID: {med.med_id})")

        elif choice == "2":
            today = date.today()
            created = manager.generate_reminders_for_day(today)
            print(f"Generated {len(created)} new reminder(s) for {today.strftime(DATE_FMT)}.")

        elif choice == "3":
            today = date.today()
            reminders = manager.get_reminders_for_day(today)
            if not reminders:
                print("No reminders for today. Try option 2 first.")
            else:
                print(f"\nReminders for {today.strftime(DATE_FMT)}:")
                for r in reminders:
                    print(f"- [{r.status}] {r.date_time} | {r.med_name} {r.dosage} (Reminder ID: {r.reminder_id})")

        elif choice == "4":
            rid = input("Enter Reminder ID: ").strip()
            status = input("Enter status (Taken/Missed): ").strip()
            try:
                ok = manager.mark_status(rid, status)
                if ok:
                    print("Updated successfully.")
                else:
                    print("Reminder ID not found.")
            except ValueError as e:
                print(e)

        elif choice == "5":
            hist = manager.history()
            if not hist:
                print("No history yet.")
            else:
                print("\n=== Reminder History ===")
                for r in hist:
                    print(f"- [{r.status}] {r.date_time} | {r.med_name} {r.dosage} (ID: {r.reminder_id})")

        elif choice == "6":
            meds = manager.list_medications()
            if not meds:
                print("No medications added yet.")
            else:
                print("\n=== Medications ===")
                for m in meds:
                    print(f"- {m.name} ({m.dosage}) times={m.times} from {m.start_date} to {m.end_date} (ID: {m.med_id})")

        elif choice == "0":
            print("Goodbye!")
            break

        else:
            print("Invalid choice.")


if __name__ == "__main__":
    menu()
