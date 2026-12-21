import csv

ids = []
with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        ids.append(row[0])

# Check for duplicates
seen = set()
duplicates = []
for i in ids:
    if i in seen:
        duplicates.append(i)
    seen.add(i)

if duplicates:
    print(f"Duplicate IDs: {duplicates}")
else:
    print("No duplicate IDs")

# Check for gaps (assuming they are PAY-XXXXX)
try:
    id_nums = [int(i.split('-')[1]) for i in ids]
    if id_nums != list(range(min(id_nums), max(id_nums) + 1)):
        missing = set(range(min(id_nums), max(id_nums) + 1)) - set(id_nums)
        print(f"Missing IDs: {sorted(list(missing))}")
    else:
        print("No missing IDs")
except Exception as e:
    print(f"Error checking gaps: {e}")

