import csv
from collections import defaultdict

payments = defaultdict(list)

with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for row in reader:
        supplier = row[2]
        amount = row[6].replace('"', '').replace(',', '')
        payments[(supplier, amount)].append(row[0])

for (supplier, amount), ids in payments.items():
    if len(ids) > 1:
        print(f"Supplier {supplier} has multiple payments of {amount}: {ids}")
