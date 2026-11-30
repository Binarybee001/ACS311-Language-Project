"""This is Joseph Thiga Samuel Work"""

"""invalid.py - runs the bank project with INVALID input; every step is rejected.
Place this file next to your bank code (saved as GrittBank.py)."""
import os
import sys

# Find GrittBank.py in this folder, a "src" folder, or any parent folder's
# "src" folder, then import it.
_folder = os.path.dirname(os.path.abspath(__file__))
_found = False
while not _found:
    for _candidate in (_folder, os.path.join(_folder, "src")):
        if os.path.exists(os.path.join(_candidate, "GrittBank.py")):
            sys.path.insert(0, _candidate)
            _found = True
            break
    if _found:
        break
    _parent = os.path.dirname(_folder)
    if _parent == _folder:
        sys.exit("Could not find GrittBank.py (looked in this folder, parent folders and their src folders).")
    _folder = _parent

from GrittBank import *

print("=== Field validation (invalid values) ===")
checks = [
    ("Full name",   validate_full_name,   "Mary"),
    ("Full name",   validate_full_name,   "Mary 0'Neil"),
    ("Email",       validate_email,       "mary.example.com"),
    ("Phone",       validate_phone,       "12345"),
    ("National ID", validate_national_id, "A1"),
    ("PIN",         validate_pin,         "12a4"),
    ("PIN",         validate_pin,         "123"),
]
for label, fn, value in checks:
    result = fn(value)
    print(f"{label:12} {value!r:20} -> {'OK' if result is None else result}")

print("\n=== Registration with bad data ===")
bank = Bank()
acc, errors = bank.register("Mary", "bad-email", "123", "x", "1")
print("Registered:", acc is not None)
for e in errors:
    print(" -", e)

print("\n=== Duplicate registration ===")
good, _ = bank.register("Mary Anne", "mary@example.com", "0712345678", "AB123456", "1234")
print("First registration worked:", good is not None)
for label, args in [
    ("same email",       ("John Doe", "MARY@example.com", "0799999999", "ZZ999999", "1111")),
    ("same phone",       ("John Doe", "john@example.com", "0712-345-678", "ZZ999999", "1111")),
    ("same National ID", ("John Doe", "john@example.com", "0799999999", "ab123456", "1111")),
]:
    acc, errors = bank.register(*args)
    print(f"{label:16} -> registered={acc is not None} | {errors[0]}")

print("\n=== Login with wrong details ===")
print("Unknown account number:", bank.get_account("0000000000"))
print("Wrong PIN accepted    :", good.check_pin("9999"))

print("\n=== Bad transactions ===")
good.deposit(100)
print("Deposit -50       :", good.deposit(-50),   "-> balance", good.get_balance())
print("Deposit 0         :", good.deposit(0),     "-> balance", good.get_balance())
print("Withdraw 1000     :", good.withdraw(1000), "-> balance", good.get_balance())
print("Withdraw -10      :", good.withdraw(-10),  "-> balance", good.get_balance())

print("\n=== Bad PIN change ===")
print("Wrong current PIN   :", good.change_pin("0000", "4321"))
print("New PIN too short   :", good.change_pin("1234", "12"))
print("New PIN not digits  :", good.change_pin("1234", "abcd"))
print("PIN still 1234      :", good.check_pin("1234"))