import csv

ids = []
with open('/documents/register.csv', mode='r') as file:
    reader = csv.reader(file)
    header = next(reader)
    for row in reader:
        ids.append(int(row[0].split('-')[1]))

ids.sort()
for i in range(ids[0], ids[-1] + 1):
    if i not in ids:
        print(f"Missing ID: PAY-{i:05d}")
