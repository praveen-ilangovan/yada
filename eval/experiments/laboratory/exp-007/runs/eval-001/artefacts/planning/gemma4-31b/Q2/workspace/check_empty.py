import csv

with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        for i, field in enumerate(row):
            if not field.strip():
                print(f"Empty field at row {row[0]}, column {i}")
