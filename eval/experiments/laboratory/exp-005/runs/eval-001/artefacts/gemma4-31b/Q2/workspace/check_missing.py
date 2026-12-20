import csv

with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for i, row in enumerate(reader, start=2):
        if any(not field.strip() for field in row):
            print(f"Line {i}: Missing value in row {row}")
