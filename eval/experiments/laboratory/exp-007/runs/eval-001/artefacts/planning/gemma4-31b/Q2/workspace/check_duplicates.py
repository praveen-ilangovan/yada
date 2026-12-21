import csv
from collections import Counter

payments = []
with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        # (Supplier, Amount, Category)
        amount = row[6].replace('"', '').replace(',', '')
        payments.append((row[2], amount, row[5]))

counts = Counter(payments)
duplicates = [p for p, count in counts.items() if count > 1]

if duplicates:
    print(f"Potential duplicate payments: {duplicates}")
else:
    print("No potential duplicate payments")
