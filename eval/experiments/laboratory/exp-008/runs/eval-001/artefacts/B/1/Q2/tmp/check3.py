import csv, re, collections, datetime

rows = []
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f):
        rows.append(row)

# --- ID gaps, exact spot ---
prev_n = 0
print("[1] ID sequence breaks:")
for r in rows:
    n = int(r['Payment ID'].split('-')[1])
    if n != prev_n + 1:
        print(f"    ... PAY-{prev_n:05d} then {r['Payment ID']} (row shows: {r['Payment date']} {r['Supplier']} {r['Amount (£)']})")
    prev_n = n

# --- Larchmont duplicate invoice ---
print("\n[4] LCL13-6316 rows:")
for r in rows:
    if r['Invoice reference'].strip() == 'LCL13-6316':
        print("   ", r)
print("    other Larchmont invoices (code usage):")
larch = [(r['Payment ID'], r['Payment date'], r['Invoice reference'], r['Amount (£)']) for r in rows if 'Larchmont' in r['Supplier']]
for x in larch: print("   ", x)

# --- subcode (prefix+2 digits) ownership ---
print("\n[14] subcode -> suppliers:")
sc = collections.defaultdict(set)
sup_sc = collections.defaultdict(set)
for r in rows:
    m = re.fullmatch(r'([A-Z]+)(\d{2})-\d{4}', r['Invoice reference'].strip())
    sup = r['Supplier'].strip()
    sc[m.group(1)+m.group(2)].add(sup)
    sup_sc[sup].add(m.group(1)+m.group(2))
multi = {k:sorted(v) for k,v in sc.items() if len(v)>1}
print("    subcodes used by MORE THAN ONE supplier:", multi if multi else "none")
multisc = {k:sorted(v) for k,v in sup_sc.items() if len(v)>1}
print("    suppliers using MORE THAN ONE subcode:", multisc if multisc else "none")

# --- near-duplicate supplier names ---
sups = sorted(set(r['Supplier'].strip() for r in rows))
def lev(a,b):
    if abs(len(a)-len(b))>3: return 99
    dp=list(range(len(b)+1))
    for i,ca in enumerate(a,1):
        prev=dp[0]; dp[0]=i
        for j,cb in enumerate(b,1):
            cur=dp[j]; dp[j]=min(dp[j]+1,dp[j-1]+1,prev+(ca!=cb)); prev=cur
    return dp[-1]
import itertools
near = [(a,b,lev(a.lower(),b.lower())) for a,b in itertools.combinations(sups,2)
        if lev(re.sub(r' (ltd|llp)$','',a,flags=re.I).lower(), re.sub(r' (ltd|llp)$','',b,flags=re.I).lower()) <= 3
        and re.sub(r' (ltd|llp)$','',a,flags=re.I).lower() != re.sub(r' (ltd|llp)$','',b,flags=re.I).lower()]
print("\n[15] near-duplicate supplier names (lev<=3):", near if near else "none")

# --- whitespace / variants ---
for field in ['Supplier','Cost centre','Category','Payment date']:
    ws = [r['Payment ID'] for r in rows if r[field] != r[field].strip()]
    print(f"[16] {field} unstripped:", ws if ws else "none")
seen = {}
for r in rows:
    seen.setdefault(r['Supplier'].strip().lower(), set()).add(r['Supplier'].strip())
print("    supplier spelling/case variants:", {k:v for k,v in seen.items() if len(v)>1} or "none")

# --- cost centres & categories ---
print("\n[17] cost centres:", dict(collections.Counter(r['Cost centre'] for r in rows)))
print("    categories:", dict(collections.Counter(r['Category'] for r in rows)))

# --- big payments & total ---
big = [(r['Payment ID'], r['Payment date'], r['Supplier'], r['Amount (£)']) for r in rows
       if float(r['Amount (£)'].strip().strip('"').replace(',','')) >= 10000]
print(f"\n[18] payments >= £10,000: {len(big)}")
for b in big: print("   ", b)
total = sum(float(r['Amount (£)'].strip().strip('"').replace(',','')) for r in rows)
print("    grand total:", f"£{total:,.2f}")

# --- weekend dates ---
wk = [(r['Payment ID'], r['Payment date'], datetime.datetime.strptime(r['Payment date'],'%d/%m/%Y').strftime('%a'))
      for r in rows if datetime.datetime.strptime(r['Payment date'],'%d/%m/%Y').weekday() >= 5]
print(f"\n[19] weekend-dated payments: {len(wk)}")
for w in wk: print("   ", w)

# --- invoice serial (last 4 digits) reuse within a supplier ---
ser = collections.Counter((r['Supplier'].strip(), re.match(r'.*?(\d{4})$', r['Invoice reference'].strip()).group(1)) for r in rows)
sdup = {k:v for k,v in ser.items() if v>1}
print("\n[20] supplier + serial reused:", sdup if sdup else "none")
