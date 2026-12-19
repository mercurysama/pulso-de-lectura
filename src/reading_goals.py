"""Local reading challenges. Only already-credited lines earn progress."""
from dataclasses import dataclass
from datetime import date, timedelta

DAILY_WORDS = 500
MEDALS = ("Bronce", "Plata", "Oro")
COLORS = ("#CD7F32", "#C0C0C0", "#F4C542")
WEEKLY_LEVELS = (3, 5, 7)
TOTAL_LEVELS = (3, 7, 14)


@dataclass(frozen=True)
class Trophy:
    period: str
    rank: int
    days: int
    week: str = ""

    @property
    def name(self):
        return f"{MEDALS[self.rank]} · {self.period}"


def add_words(record, count, day=None, *, span=None):
    if count <= 0:
        return
    if span is not None:
        start, end = span
        if end <= start:
            return
        # Coordinates in the original text survive font, rotation and wraps.
        # A partial overlap is conservatively not credited to avoid inflation.
        existing = record.get("goal_text_spans", [])
        if any(start < b and end > a for a, b in existing):
            return
        merged = []
        for a, b in sorted([*existing, [start, end]]):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        record["goal_text_spans"] = merged
    key = (day or date.today()).isoformat()
    days = record.setdefault("goal_words_by_day", {})
    days[key] = days.get(key, 0) + count


def daily_totals(records):
    totals = {}
    for record in records:
        for key, count in record.get("goal_words_by_day", {}).items():
            if type(count) is int and count > 0:
                try:
                    day = date.fromisoformat(key)
                except ValueError:
                    continue
                totals[day] = totals.get(day, 0) + count
    return totals


def monday(day):
    return day - timedelta(days=day.weekday())


def progress(records, today=None):
    today = today or date.today()
    totals = daily_totals(records)
    met = [day for day, count in totals.items() if count >= DAILY_WORDS]
    weeks = {}
    for day in met:
        week = monday(day)
        weeks[week] = weeks.get(week, 0) + 1
    trophies = [Trophy("Metas diarias", rank, days)
                for rank, days in enumerate(TOTAL_LEVELS) if len(met) >= days]
    for week in sorted(weeks, reverse=True):
        trophies += [Trophy("Reto semanal", rank, days, week.isoformat())
                     for rank, days in enumerate(WEEKLY_LEVELS) if weeks[week] >= days]
    return totals.get(today, 0), weeks.get(monday(today), 0), trophies


def share_message(trophy, title=""):
    message = f"Conseguí {trophy.name} en Pulso de Lectura: {trophy.days} días con mi meta de {DAILY_WORDS} palabras."
    if trophy.week:
        message += f" Semana del {trophy.week}."
    return message + (f" Mi lectura actual: «{title}»." if title else "")
