import csv, re, collections

rows = []
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f):
        rows.append(row)

# [7 redo] prefix = initials of name words INCLUDING Ltd/LLP as L
def initials(name):
    out = []
    for w in re.split(r'[\s/&]+', name):
        if not w: continue
        if w.lower() in ('and','the'): continue
        out.append(w[0].upper())
    return ''.join(out)

mismatch = []
for row in rows:
    sup = row['Supplier'].strip()
    m = re.match(r'([A-Za-z]+)', row['Invoice reference'].strip())
    pref = m.group(1).upper() if m else '?'
    if pref != initials(sup):
        mismatch.append((row['Payment ID'], sup, pref, initials(sup), row['Invoice reference']))
print("[7redo] true prefix mismatches:", len(mismatch))
for x in mismatch: print("   ", x)

# [7b] prefix collisions: different suppliers sharing a prefix
pref_map = collections.defaultdict(set)
for row in rows:
    sup = row['Supplier'].strip()
    m = re.match(r'([A-Za-z]+)', row['Invoice reference'].strip())
    if m: pref_map[m.group(1).upper()].add(sup)
coll = {k:v for k,v in pref_map.items() if len(v)>1}
print("    prefixes shared by >1 supplier:", coll)

# [1 redo] exact location of ID gap(s)
print("\n[1redo] rows 598-605:")
for r in rows[597:605]:
    print("   ", r)
# list ALL non-sequential transitions
prev_n = 0
for r in rows:
    n = int(r['Payment ID'].split('-')[1])
    if n != prev_n + 1:
        print("    gap: previous ID", f"PAY-{prev_n:05d}", "-> next ID", r['Payment ID'])
    prev_n = n

# [4 redo] the two Larchmont rows in full
print("\n[4redo] LCL13-6316 rows:")
for r in rows:
    if r['Invoice reference'].strip() == 'LCL13-6316':
        print("   ", r)
# other Larchmont invoices for context
print("    all Larchmont invoices:")
for r in rows:
    if 'Larchmont' in r['Supplier']:
        print("   ", r['Payment ID'], r['Payment date'], r['Invoice reference'], r['Amount (£)'])

# invoice reference format
badfmt = [r['Payment ID']+': '+r['Invoice reference'] for r in rows
          if not re.fullmatch(r'[A-Z]{2,4}\d{2}-\d{4}', r['Invoice reference'].strip())]
print("\n[9] malformed invoice refs:", badfmt if badfmt else "none")

# whitespace / case issues in text fields
for field in ['Supplier','Cost centre','Category']:
    ws = [r['Payment ID'] for r in rows if r[field] != r[field].strip()]
    print(f"[10] {field}: unstripped values:", ws if ws else "none")
supci = collections.Counter(r['Supplier'].strip().lower() for r in rows)
casevar = {}
seen = {}
for r in rows:
    k = r['Supplier'].strip().lower()
    seen.setdefault(k, set()).add(r['Supplier'].strip())
casevar = {k:v for k,v in seen.items() if len(v)>1}
print("    supplier name case/spelling variants:", casevar if casevar else "none")
# near-duplicate supplier names (same 'type' word, edit distance small)
sups = sorted(set(r['Supplier'].strip() for r in rows))
import itertools
def lev(a,b):
    a=a.lower(); b=b.lower()
    if abs(len(a)-len(b))>3: return 99
    dp=list(range(len(b)+1))
    for i,ca in enumerate(a,1):
        prev=dp[0]; dp[0]=i
        for j,cb in enumerate(b,1):
            cur=dp[j]; dp[j]=min(dp[j]+1,dp[j-1]+1,prev+(ca!=cb)); prev=cur
    return dp[-1]
near = set()
for a,b in itertools.combinations(sups,2):
    base_a = re.sub(r' (ltd|llp)$','',a,flags=re.I)
    base_b = re.sub(r' (ltd|llp)$','',b,flags=re.I)
    if base_a != base_b and lev(base_a, base_b) <= 3:
        near.add((a,b,lev(base_a,base_b)))
print("    near-duplicate supplier names (lev<=3):", sorted(near) if near else "none")

# cost centres list
print("\n[11] cost centres:", dict(collections.Counter(r['Cost centre'] for r in rows)))

# amounts >= 10000
big = [(r['Payment ID'], r['Payment date'], r['Supplier'], r['Amount (£)']) for r in rows if float(r['Amount (£)'].strip().strip('"').replace(',','')) >= 10000]
print("\n[12] payments >= £10,000:", len(big))
for b in big: print("   ", b)

# total
total = sum(float(r['Amount (£)'].strip().strip('"').replace(',','')) for r in rows)
print("    TOTAL:", f"{total:,.2f}")

# weekend payments
import datetime
wk = []
for r in rows:
    d = datetime.datetime.strptime(r['Payment date'].strip(), '%d/%m/%Y')
    if d.weekday() >= 5:
        wk.append((r['Payment ID'], r['Payment date'], d.strftime('%a')))
print("\n[13] weekend-dated payments:", len(wk))
for w in wk[:10]: print("   ", w)
