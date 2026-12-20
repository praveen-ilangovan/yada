import csv
from collections import defaultdict

prefixes = defaultdict(set)

with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for row in reader:
        supplier = row[2]
        invoice = row[3]
        # Get the part before the first hyphen
        prefix = invoice.split('-')[0] if '-' in invoice else invoice[:3]
        prefixes[supplier].add(prefix)

for supplier, prefix_set in prefixes.items():
    if len(prefix_set) > 1:
        print(f"Supplier {supplier} has multiple prefixes: {prefix_set}")
