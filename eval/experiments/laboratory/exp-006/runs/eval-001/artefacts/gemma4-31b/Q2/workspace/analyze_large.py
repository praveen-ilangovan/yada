import csv

with open('/documents/register.csv', mode='r') as file:
    reader = csv.DictReader(file)
    for row in reader:
        amount_str = row['Amount (£)'].replace('"', '').replace(',', '')
        try:
            amount = float(amount_str)
            if amount >= 10000:
                print(f"Payment ID: {row['Payment ID']}, Amount: {amount}, Supplier: {row['Supplier']}, Invoice: {row['Invoice reference']}")
        except ValueError:
            pass
