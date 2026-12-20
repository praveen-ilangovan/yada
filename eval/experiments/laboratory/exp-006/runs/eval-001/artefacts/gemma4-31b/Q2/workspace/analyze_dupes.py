import csv
from collections import defaultdict

invoice_map = defaultdict(list)
with open('/documents/register.csv', mode='r') as file:
    reader = csv.DictReader(file)
    for row in reader:
        invoice_map[row['Invoice reference']].append(row['Payment ID'])

for inv, ids in invoice_map.items():
    if len(ids) > 1:
        print(f"Invoice {inv}: {ids}")
