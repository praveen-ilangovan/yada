import csv
from collections import Counter, defaultdict
rows=[]
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f):
        rows.append(row)

# Is the file in ascending ID order?
ids=[int(row['Payment ID'].split('-')[-1]) for row in rows]
print("File sorted by ID ascending:", ids==sorted(ids))
print("IDs 598..605 in file:", [i for i in range(598,606) if i in set(ids)])

# Duplicate invoice references
inv=Counter(row['Invoice reference'] for row in rows)
dup=[(k,v) for k,v in inv.items() if v>1]
print("\nDuplicate invoice refs (full):",dup[:20],"count=",len(dup))

# Duplicate supplier+invoice-number (ignoring prefix)
def snum(row):
    return (row['Supplier'], row['Invoice reference'].split('-')[1])
sc=Counter(snum(r) for r in rows)
sdup=[(k,v) for k,v in sc.items() if v>1]
print("Duplicate supplier+invoice-number:",sdup[:20],"count=",len(sdup))

# Full duplicate rows (all fields same)
full=Counter(tuple(row[k] for k in row) for row in rows)
fdup=[(k,v) for k,v in full.items() if v>1]
print("Exact duplicate rows:",fdup[:20],"count=",len(fdup))

# Rows that share supplier+amount+date (near-dupes)
near=Counter((row['Supplier'],row['Payment date'],row['Amount (£)']) for row in rows)
ndup=[(k,v) for k,v in near.items() if v>1]
print("Same supplier+date+amount (possible dupes):",ndup[:30],"count=",len(ndup))

# For each invoice number used more than once within a supplier, show the IDs
print("\nDetail of supplier+invoice-number dupes:")
for k,v in sdup:
    matching=[row['Payment ID'] for row in rows if snum(row)==k]
    print("  ",k,"->",matching)
