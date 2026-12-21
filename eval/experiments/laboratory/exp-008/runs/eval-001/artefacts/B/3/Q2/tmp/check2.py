import csv, re, collections, datetime

rows=[]
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f): rows.append(row)

def pamt(s): return float(s.replace(',',''))
def pdate(s):
    d,m,y=map(int,s.split('/')); return datetime.date(y,m,d)

# supplier -> invoice code map
smap=collections.defaultdict(collections.Counter)
for r in rows:
    code=re.match(r'([A-Za-z]{3})',r['Invoice reference'])
    smap[r['Supplier']][code.group(1) if code else '???']+=1
multi={k:dict(v) for k,v in smap.items() if len(v)>1}
print("suppliers with multiple invoice codes:",multi)
print()
# suppliers sharing a code
cmap=collections.defaultdict(list)
for s,c in smap.items():
    for code,n in c.items(): cmap[code].append((s,n))
print("codes shared by >1 supplier:")
for code,l in sorted(cmap.items()):
    if len(l)>1: print("  ",code,l)
print()
# rows around the gap
for i,r in enumerate(rows):
    n=int(r['Payment ID'].split('-')[1])
    if 598<=n<=604 or n>=1001:
        print(r)
print()
# the duplicated invoice
for r in rows:
    if r['Invoice reference']=='LCL13-6316': print(r)
print()
# near-duplicate payments: same supplier, same amount within 3 days
sd=collections.defaultdict(list)
for r in rows:
    sd[(r['Supplier'],pamt(r['Amount (£)']))].append(r)
for k,l in sd.items():
    if len(l)>1:
        print("same supplier+amount:",k)
        for r in l: print("   ",r['Payment ID'],r['Payment date'],r['Invoice reference'])
print()
# same supplier, same day, sum >= 10000 (possible split to avoid approval threshold)
byday=collections.defaultdict(list)
for r in rows: byday[(r['Supplier'],pdate(r['Payment date']))].append(r)
for k,l in byday.items():
    if len(l)>1 and sum(pamt(r['Amount (£)']) for r in l)>=10000:
        tot=sum(pamt(r['Amount (£)']) for r in l)
        print("same supplier same day, combined >=10k:",k,[r['Payment ID'] for r in l],[r['Amount (£)'] for r in l],round(tot,2))
print()
# payments >= 10000
big=[(r['Payment ID'],r['Payment date'],r['Supplier'],r['Amount (£)']) for r in rows if pamt(r['Amount (£)'])>=10000]
print("payments >= £10,000:",len(big))
for b in big: print("   ",b)
