import csv, re, collections, datetime

rows = []
with open('/documents/register.csv') as f:
    r = csv.DictReader(f)
    fields = r.fieldnames
    for i, row in enumerate(r, start=1):
        rows.append(row)

print("FIELDS:", fields)
print("N ROWS:", len(rows))

def parse_date(s):
    try:
        d = datetime.datetime.strptime(s.strip(), '%d/%m/%Y')
        return d
    except Exception:
        return None

def parse_amt(s):
    s = s.strip().replace('"','').replace(',','').replace('£','').strip()
    try:
        return float(s)
    except Exception:
        return None

# 1. Payment ID sequence
ids = [row['Payment ID'] for row in rows]
expected = [f"PAY-{n:05d}" for n in range(1, len(rows)+1)]
bad_ids = [(i, ids[i-1], expected[i-1]) for i in range(1, len(rows)+1) if ids[i-1] != expected[i-1]]
print("\n[1] ID sequence mismatches:", bad_ids[:20] if bad_ids else "none")
dup_ids = [k for k,v in collections.Counter(ids).items() if v>1]
print("    duplicate IDs:", dup_ids if dup_ids else "none")

# 2. Dates: valid? in range? non-decreasing?
start = datetime.datetime(2024,4,1)
end = datetime.datetime(2025,3,31)
unparseable, out_of_range, out_of_order = [], [], []
prev = None
for row in rows:
    d = parse_date(row['Payment date'])
    if d is None:
        unparseable.append(row['Payment ID']+': '+row['Payment date'])
        continue
    if not (start <= d <= end):
        out_of_range.append((row['Payment ID'], row['Payment date'], d.strftime('%Y-%m-%d')))
    if prev is not None and d < prev:
        out_of_order.append((row['Payment ID'], row['Payment date']))
    prev = d
print("\n[2] Unparseable dates:", unparseable if unparseable else "none")
print("    Out of FY range:", out_of_range if out_of_range else "none")
print("    Out of order (date decreases vs previous row):", out_of_order if out_of_order else "none")

# 3. Amounts
bad_amt, nonpos = [], []
for row in rows:
    a = parse_amt(row['Amount (£)'])
    raw = row['Amount (£)'].strip().strip('"')
    if a is None:
        bad_amt.append((row['Payment ID'], raw))
        continue
    if a <= 0:
        nonpos.append((row['Payment ID'], raw))
print("\n[3] Unparseable amounts:", bad_amt if bad_amt else "none")
print("    Zero/negative amounts:", nonpos if nonpos else "none")
fmt = collections.Counter()
for row in rows:
    raw = row['Amount (£)'].strip().strip('"')
    fmt[bool(re.fullmatch(r'-?\d{1,3}(,\d{3})*\.\d\d', raw))] += 1
print("    well-formed amount count / other:", dict(fmt))

# 4. Exact duplicate rows / duplicate invoice refs
full = collections.Counter((row['Supplier'], row['Invoice reference'], row['Amount (£)'].strip().strip('"'), row['Payment date']) for row in rows)
dups = {k:v for k,v in full.items() if v>1}
print("\n[4] Fully duplicated payment tuples:", dups if dups else "none")
inv = collections.Counter((row['Supplier'], row['Invoice reference']) for row in rows)
invdup = {k:v for k,v in inv.items() if v>1}
print("    repeated (supplier, invoice ref) pairs:", invdup if invdup else "none")
inv_only = collections.Counter(row['Invoice reference'] for row in rows)
invonly = {k:v for k,v in inv_only.items() if v>1}
print("    repeated invoice refs (any supplier):", invonly if invonly else "none")

# 5. Cost centre: number<->name consistency
cn = collections.defaultdict(set)   # number -> names
nc = collections.defaultdict(set)   # name -> numbers
weird = []
for row in rows:
    cc = row['Cost centre'].strip()
    m = re.fullmatch(r'CC-(\d+)\s+(.*)', cc)
    if not m:
        weird.append((row['Payment ID'], cc)); continue
    num, name = m.group(1), m.group(2).strip()
    cn[num].add(name); nc[name].add(num)
print("\n[5] Malformed cost centres:", weird if weird else "none")
c1 = {k:v for k,v in cn.items() if len(v)>1}
c2 = {k:v for k,v in nc.items() if len(v)>1}
print("    same number, different names:", c1 if c1 else "none")
print("    same name, different numbers:", c2 if c2 else "none")
print("    distinct cost centres:", len(nc), "| distinct numbers:", len(cn))

# 6. Categories
cats = collections.Counter(row['Category'].strip() for row in rows)
print("\n[6] Categories:", dict(cats))

# 7. Invoice prefix vs supplier initials
def initials(name):
    words = [w for w in re.split(r'[\s/&]+', name) if w and w.lower() not in ('ltd','llp','plc','and','the')]
    return ''.join(w[0] for w in words).upper()
mismatch = []
sup_seen = {}
for row in rows:
    sup = row['Supplier'].strip()
    m = re.match(r'([A-Za-z]+)', row['Invoice reference'].strip())
    pref = m.group(1).upper() if m else ''
    ini = initials(sup)
    if pref != ini:
        mismatch.append((row['Payment ID'], sup, pref, ini))
print("\n[7] Invoice-prefix != supplier initials:", len(mismatch))
for x in mismatch[:20]: print("   ", x)

# 8. Supplier names: near-duplicate / variant spellings
sups = sorted(set(row['Supplier'].strip() for row in rows))
print("\n[8] Distinct suppliers:", len(sups))
for s in sups: print("    ", s)
