import csv

with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    header = next(reader)
    for row in reader:
        if len(row) < 7:
            continue
        amount_str = row[6].replace('"', '').replace(',', '')
        try:
            amount = float(amount_str)
            if amount >= 10000:
                print(f"Row: {row}, Amount: {amount}")
        except ValueError:
            continue
