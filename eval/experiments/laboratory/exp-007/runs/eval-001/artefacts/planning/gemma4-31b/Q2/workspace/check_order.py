import csv
from datetime import datetime

dates = []
with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        dates.append(datetime.strptime(row[1], '%d/%m/%Y'))

for i in range(len(dates) - 1):
    if dates[i+1] < dates[i]:
        print(f"Date order discrepancy: {dates[i]} -> {dates[i+1]} at index {i}")
