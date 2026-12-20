import csv

with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for i, row in enumerate(reader, start=2):
        amount_str = row[6].replace('"', '').replace(',', '')
        try:
            amount = float(amount_str)
            if amount <= 0:
                print(f"Line {i}: Amount is zero or negative: {amount}")
        except ValueError:
            print(f"Line {i}: Amount is not a number: {amount_str}")
