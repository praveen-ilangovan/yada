import csv

pairs = set()
with open('/documents/register.csv', mode='r') as file:
    reader = csv.DictReader(file)
    for row in reader:
        pairs.add((row['Cost centre'], row['Category']))

for p in sorted(list(pairs)):
    print(f"{p[0]} - {p[1]}")
