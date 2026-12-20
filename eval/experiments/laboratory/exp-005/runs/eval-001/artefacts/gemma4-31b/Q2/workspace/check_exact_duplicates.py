import csv
from collections import defaultdict

seen = defaultdict(list)

with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for row in reader:
        # (Supplier, Invoice reference, Amount)
        key = (row[2], row[3], row[6].replace('"', '').replace(',', ''))
        seen[key].append(row[0])

for key, ids in seen.items():
    if len(ids) > 1:
        print(f"Duplicate found for {key}: {ids}")
