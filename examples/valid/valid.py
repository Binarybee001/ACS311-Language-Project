"""This is Joseph Thiga Samuel work"""

"""valid.py - runs the bank project with VALID input; every step succeeds.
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

print("=== Field validation (valid values) ===")
checks = [
    ("Full name",   validate_full_name,   "Mary Anne O'Neil"),
    ("Email",       validate_email,       "mary@example.com"),
    ("Phone",       validate_phone,       "+254 712-345-678"),
    ("National ID", validate_national_id, "AB123456"),
    ("PIN",         validate_pin,         "1234"),
]
for label, fn, value in checks:
    result = fn(value)
    print(f"{label:12} {value!r:22} -> {'OK' if result is None else result}")

print("\n=== Registration ===")
bank = Bank()
acc, errors = bank.register("Mary Anne O'Neil", "Mary@Example.com",
                            "+254 712-345-678", "ab123456", "1234")
print("Registered:", acc is not None, "| errors:", errors)
print("Account number:", acc.account_number, "(10 digits)")
print("Stored name :", acc.full_name)
print("Stored email:", acc.email)
print("Stored phone:", acc.phone)
print("Stored ID   :", acc.national_id)

print("\n=== Login ===")
found = bank.get_account(acc.account_number)
print("Account found:", found is acc)
print("PIN correct  :", found.check_pin("1234"))

print("\n=== Transactions ===")
print("Deposit 500   :", acc.deposit(500),  "-> balance", acc.get_balance())
print("Withdraw 200  :", acc.withdraw(200), "-> balance", acc.get_balance())
print("Withdraw 300  :", acc.withdraw(300), "-> balance", acc.get_balance())

print("\n=== Change PIN ===")
print("Change 1234 -> 4321:", acc.change_pin("1234", "4321"))
print("New PIN works      :", acc.check_pin("4321"))