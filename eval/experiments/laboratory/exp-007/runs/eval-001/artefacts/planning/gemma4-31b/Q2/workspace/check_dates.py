import csv
from datetime import datetime

start_date = datetime(2024, 4, 1)
end_date = datetime(2025, 3, 31)

with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        try:
            pay_date = datetime.strptime(row[1], '%d/%m/%Y')
            if pay_date < start_date or pay_date > end_date:
                print(f"Date out of range: {row}")
        except ValueError:
            print(f"Invalid date: {row}")
