import csv
from collections import Counter, defaultdict
rows=[]
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f):
        rows.append(row)

ids=[int(row['Payment ID'].split('-')[-1]) for row in rows]
print("max id:",max(ids))
print("ids 995..1001 present?:",[i for i in range(995,1002) if i in set(ids)])

# Supplier -> set of invoice prefixes (first 3 letters)
pref=defaultdict(set)
for row in rows:
    s=row['Supplier']; inv=row['Invoice reference']
    p=inv.split('-')[0]
    pref[s].add(p)
print("\nSuppliers with >1 invoice prefix or prefix not matching initials:")
for s,ps in sorted(pref.items()):
    if len(ps)>1:
        print(" MULTIPREFIX",s,ps)
# Build expected prefix from name initials (first letter of words, skip LLP/Ltd etc?)
def initials(name):
    parts=[w for w in name.split() ]
    return ''.join(w[0] for w in parts if w[0].isalpha())
print("\nAll supplier->prefix mappings:")
for s,ps in sorted(pref.items()):
    print(f"  {s:40s} -> {sorted(ps)}")

# Cost centres
cc=Counter(row['Cost centre'] for row in rows)
print("\nCost centres:")
for k,v in sorted(cc.items()):
    print(f"  {k:30s} {v}")

# Categories
cat=Counter(row['Category'] for row in rows)
print("\nCategories:")
for k,v in sorted(cat.items()):
    print(f"  {k:25s} {v}")
