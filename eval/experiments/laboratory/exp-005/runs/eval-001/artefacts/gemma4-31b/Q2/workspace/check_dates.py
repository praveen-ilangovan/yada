import csv
from datetime import datetime

dates = []
with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for row in reader:
        dates.append(datetime.strptime(row[1], '%d/%m/%Y'))

for i in range(len(dates) - 1):
    if dates[i+1] < dates[i]:
        print(f"Date discrepancy: Line {i+3} date {dates[i+1]} is before Line {i+2} date {dates[i]}")
