import csv, re
from datetime import datetime

rows=[]
with open('/documents/register.csv') as f:
    r=csv.DictReader(f)
    fields=r.fieldnames
    for row in r:
        rows.append(row)

print("Fields:",fields)
print("Total rows:",len(rows))

# 1. Payment ID sequential / gaps / dupes
ids=[row['Payment ID'] for row in rows]
def num(pid):
    return int(pid.split('-')[-1])
nums=[num(p) for p in ids]
seq=list(range(min(nums),max(nums)+1))
missing=[n for n in seq if n not in set(nums)]
from collections import Counter
c=Counter(nums)
dupes=[n for n,cnt in c.items() if cnt>1]
print("\nID range:",min(nums),max(nums))
print("Missing IDs:",[f"PAY-{n:05d}" for n in missing])
print("Duplicate IDs:",[f"PAY-{n:05d}" for n in dupes])

# 2. Date range
def pd(s):
    d,m,y=s.split('/')
    return datetime(int(y),int(m),int(d))
dates=[pd(row['Payment date']) for row in rows]
print("\nMin date:",min(dates).date(),"Max date:",max(dates).date())
outof=[row['Payment ID'] for row,d in zip(rows,dates) if d<datetime(2024,4,1) or d>datetime(2025,3,31)]
print("Dates outside FY 2024/25:",outof)
# invalid date format / impossible dates
badfmt=[]
for row in rows:
    try:
        pd(row['Payment date'])
    except Exception as e:
        badfmt.append((row['Payment ID'],row['Payment date'],str(e)))
print("Unparseable dates:",badfmt)

# 3. Dates non-decreasing in payment (ID) order
outoforder=[]
prev=None
for row,d in zip(rows,dates):
    if prev is not None and d<prev:
        outoforder.append((row['Payment ID'],d.date(),prev.date()))
    prev=d
print("Rows where date earlier than previous row:",outoforder[:20],"count=",len(outoforder))

# 4. Amounts
def amt(s):
    return float(s.replace(',','').strip().strip('"'))
amtbad=[]
for row in rows:
    try:
        a=amt(row['Amount (£)'])
        if a<0:
            amtbad.append((row['Payment ID'],row['Amount (£)']))
    except Exception as e:
        amtbad.append((row['Payment ID'],row['Amount (£)'],'ERR',str(e)))
print("\nNegative/unparseable amounts:",amtbad)
# amounts >=10000
big=[(row['Payment ID'],row['Amount (£)'],row['Supplier'],row['Payment date']) for row in rows if amt(row['Amount (£)'])>=10000]
print("Amounts >= £10,000:",big)
print("Total sum:",round(sum(amt(row['Amount (£)']) for row in rows),2))
