import csv
from collections import Counter

invoices = []
with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        invoices.append(row[3])

counts = Counter(invoices)
duplicates = [inv for inv, count in counts.items() if count > 1]

if duplicates:
    print(f"Duplicate Invoice references: {duplicates}")
else:
    print("No duplicate Invoice references")
