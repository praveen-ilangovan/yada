import csv

suppliers = set()
with open('/documents/register.csv', mode='r') as file:
    reader = csv.DictReader(file)
    for row in reader:
        suppliers.add(row['Supplier'])

for s in sorted(list(suppliers)):
    print(s)
