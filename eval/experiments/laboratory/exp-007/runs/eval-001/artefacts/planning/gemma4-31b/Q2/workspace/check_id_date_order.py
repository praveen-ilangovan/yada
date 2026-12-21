import csv
from datetime import datetime

data = []
with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        data.append((int(row[0].split('-')[1]), datetime.strptime(row[1], '%d/%m/%Y')))

for i in range(len(data) - 1):
    if data[i+1][1] < data[i][1]:
        print(f"Date order discrepancy: {data[i]} -> {data[i+1]}")
    elif data[i+1][1] == data[i][1]:
        # Same date, should be fine
        pass
