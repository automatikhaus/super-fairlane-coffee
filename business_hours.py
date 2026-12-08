"""Single source of truth for the instructor's Detroit business hours."""
from datetime import datetime, time
from zoneinfo import ZoneInfo

OPERATION_HOURS = {
    'Monday': '07:00am - 07:00pm',
    'Tuesday': '07:00am - 07:00pm',
    'Wednesday': '07:00am - 05:00pm',
    'Thursday': '07:00am - 07:00pm',
    'Friday': '07:00am - 10:00pm',
    'Saturday': '10:00am - 10:00pm',
    'Sunday': '10:00am - 10:00pm',
}

def now_local():
    return datetime.now(ZoneInfo('America/Detroit'))

def bounds(day):
    start, end = OPERATION_HOURS[day.strftime('%A')].split(' - ')
    return tuple(datetime.strptime(v.upper(), '%I:%M%p').time() for v in (start, end))

def slots_for(day):
    start, end = bounds(day)
    return [f'{h:02}:00' for h in range(start.hour, end.hour)]

def is_open(moment=None):
    moment = moment or now_local()
    start, end = bounds(moment.date())
    return start <= moment.time().replace(tzinfo=None) < end
