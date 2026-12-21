import csv, re, collections

rows=[]
with open('/documents/register.csv') as f:
    r=csv.DictReader(f)
    for row in r:
        rows.append(row)
print("data rows:",len(rows))

# 1. ID sequence
ids=[r['Payment ID'] for r in rows]
nums=[int(i.split('-')[1]) for i in ids]
exp=list(range(1,1001))
missing=[n for n in exp if n not in set(nums)]
extra=[n for n in set(nums) if n>1000]
dup=[n for n,c in collections.Counter(nums).items() if c>1]
print("missing IDs:",missing," extra:",extra," dups:",dup)

# duplicates of whole rows / invoice refs
inv=collections.Counter(r['Invoice reference'] for r in rows)
print("dup invoices:",[ (k,v) for k,v in inv.items() if v>1])

def pdate(s):
    d,m,y=map(int,s.split('/'))
    return (y,m,d)
def pamt(s):
    return float(s.replace(',',''))

# 2. date ordering and range
prev=None
bad_order=[]
bad_range=[]
bad_dates=[]
for i,r in enumerate(rows):
    try:
        d=pdate(r['Payment date'])
    except Exception as e:
        bad_dates.append((i+1,r)); continue
    if not ( (2024,4,1)<=d<=(2025,3,31) ): bad_range.append((r['Payment ID'],r['Payment date']))
    if prev and d<prev: bad_order.append((r['Payment ID'],r['Payment date']))
    prev=d
print("bad dates:",bad_dates)
print("out of range:",bad_range)
print("order violations:",bad_order)

# invalid calendar dates
import datetime
for r in rows:
    d,m,y=map(int,r['Payment date'].split('/'))
    try: datetime.date(y,m,d)
    except: print("impossible date:",r['Payment ID'],r['Payment date'])

# 3. malformed / negative amounts
for r in rows:
    a=r['Amount (£)']
    if not re.fullmatch(r'\d{1,3}(,\d{3})*\.\d{2}|\d+\.\d{2}',a):
        print("malformed amount:",r['Payment ID'],repr(a))
    else:
        v=float(a.replace(',',''))
        if v<=0: print("nonpositive amount:",r['Payment ID'],a)

# 4. supplier invoice prefix mismatch
sup=collections.Counter()
for r in rows: sup[r['Supplier']]+=1
def code_from_name(name):
    parts=re.split(r'[^A-Za-z]+',name)
    parts=[p for p in parts if p]
    if not parts: return None
    first=parts[0]
    # common corporate words to skip
    return first
mism=[]
for r in rows:
    pref=r['Invoice reference'].split('-')[0]
    name=r['Supplier']
    words=[w for w in re.split(r'[^A-Za-z]+',name) if w]
    if words and pref not in [w[:3] for w in words]:
        mism.append((r['Payment ID'],name,pref))
print("prefix mismatches:",len(mism))
for m in mism[:40]: print("  ",m)

# 5. cost centre validity
cc=collections.Counter(r['Cost centre'] for r in rows)
print("cost centres:",dict(cc))

# 6. categories
cat=collections.Counter(r['Category'] for r in rows)
print("categories:",dict(cat))

# 7. suppliers list
print("num suppliers:",len(sup))

# 8. whitespace/oddities in fields
for r in rows:
    for k,v in r.items():
        if v!=v.strip() or '  ' in v:
            print("whitespace issue:",r['Payment ID'],k,repr(v))
