import csv

with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        if len(row) != 7:
            print(f"Row with {len(row)} columns: {row}")
