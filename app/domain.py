"""It is used for the registration rules check"""
import calendar
import re
from datetime import date

# here the class uses inhertance properties if inherits the behaviour of Value error 
class RequestError(ValueError):
    pass

# where this function is used to clean the data 
def clean_text(data, key, limit):
    value = data.get(key)
    if not isinstance(value, str):
        raise RequestError(f"Enter a valid {key}")
    value = value.strip()
    if not value or len(value) > limit:
        raise RequestError(f"Enter a valid {key} (maximum {limit} characters)")
    if not value.isprintable():
        raise RequestError(f"Enter the valid {key} characters after /  are not allowed")
    return value

# where this function is used to validate the email

def email_address(data):
    email = clean_text(data, "email", 100).lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise RequestError("Enter an email address such as name@gmail.com")
    return email
# where this function is used to check the details of the students
def member_values(data):
    name = clean_text(data, "full_name", 100)
    address = clean_text(data, "address", 255)
    phone = clean_text(data, "contact_number", 15)
    if not re.fullmatch(r"\+?[0-9]{7,15}", phone):
        raise RequestError("Enter 7 to 15 phone digits, optionally starting with + (15 characters total)")
    months = data.get("membership_duration")
    if type(months) is not int or months not in (6, 12):
        raise RequestError("Choose a membership of 6 or 12 months.")
    return name, address, phone, email_address(data), months

# This function converts the library registration number to the registration_id of Mysql

def registration_id(data):
    number = clean_text(data, "registration_number", 13).upper()
    if not re.fullmatch(r"LIB[0-9]{5,10}", number):
        raise RequestError("Enter a registration number such as LIB00001.")
    return int(number[3:])

# this function calculates the membership_duration and status

def membership_details(row, today=None):
    member_id, name, months, registered = row
    start = date.fromisoformat(str(registered)[:10])
    year, month_index = divmod(start.year * 12 + start.month - 1 + months, 12)
    month = month_index + 1
    expiry = date(year, month, min(start.day, calendar.monthrange(year, month)[1]))
    return dict(registration_number=f"LIB{member_id:05d}", full_name=name,
                membership_duration=months, registered=str(start), expires=str(expiry),
                membership_status="Active" if (today or date.today()) < expiry else "Expired")

