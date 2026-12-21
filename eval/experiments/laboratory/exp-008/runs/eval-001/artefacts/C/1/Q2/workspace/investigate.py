import csv, re, datetime, collections

rows = []
with open('/documents/register.csv', newline='') as f:
    r = csv.reader(f)
    header = next(r)
    for i, row in enumerate(r, start=2):  # file line number
        rows.append((i, row))

print("HEADER:", header)
print("NUM DATA ROWS:", len(rows))

# 1. Structural
fieldcounts = collections.Counter(len(row) for _, row in rows)
print("FIELD COUNTS:", dict(fieldcounts))

ids = [row[0] for _, row in rows]
expected = [f"PAY-{n:05d}" for n in range(1, len(rows)+1)]
id_mismatch = [(rows[i][0], ids[i], expected[i]) for i in range(len(rows)) if ids[i] != expected[i]]
print("ID MISMATCHES (fileline, got, expected):", id_mismatch[:20], "count:", len(id_mismatch))

# 2. Dates
date_re = re.compile(r'^(\d{1,2})/(\d{1,2})/(\d{4})$')
def parse_date(s):
    m = date_re.match(s)
    if not m: return None, 'malformed'
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return datetime.date(y, mo, d), None
    except ValueError:
        return None, 'invalid date'

dates = []
date_issues = []
for line, row in rows:
    dt, err = parse_date(row[1])
    if err:
        date_issues.append((line, row[0], row[1], err))
    elif not (datetime.date(2024,4,1) <= dt <= datetime.date(2025,3,31)):
        date_issues.append((line, row[0], row[1], 'outside FY window'))
    dates.append((line, row[0], dt))
print("\nDATE ISSUES:", date_issues)

# order check: dates non-decreasing by row order
prev = None
order_viol = []
for line, pid, dt in dates:
    if dt is None: continue
    if prev is not None and dt < prev[2]:
        order_viol.append((pid, str(dt), "after", prev[0], str(prev[2])))
    prev = (pid, str(dt), dt)
print("ORDER VIOLATIONS (later date after earlier one):", order_viol[:20], "count:", len(order_viol))

# 3. Amounts
amt_re = re.compile(r'^"?\s*£?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?)\s*"?$')
amts = []
amt_issues = []
for line, row in rows:
    a = row[6]
    m = amt_re.match(a)
    if not m:
        # try lenient
        try:
            v = float(a.replace('"','').replace(',','').replace('£','').replace(' ',''))
        except Exception:
            amt_issues.append((line, row[0], a, 'non-numeric'))
            amts.append((line,row[0],None)); continue
    else:
        v = float(m.group(1).replace(',',''))
    if v < 0: amt_issues.append((line, row[0], a, 'negative'))
    dec = a.replace('"','').split('.')[-1]
    if '.' in a.replace('"','') and len(a.replace('"','').split('.')[-1]) > 2:
        amt_issues.append((line, row[0], a, '>2dp'))
    amts.append((line, row[0], v))
print("\nAMOUNT ISSUES:", amt_issues)
vals = [v for _,_,v in amts if v is not None]
print("MIN/MAX/MEAN:", min(vals), max(vals), round(sum(vals)/len(vals),2))
print("TOTAL:", round(sum(vals),2))

# 7. >= 10000
big = [(pid, a) for line,pid,a in amts if a is not None and a >= 10000]
print("\nPAYMENTS >= 10000:", big)
near = [(pid, a) for line,pid,a in amts if a is not None and 9000 <= a < 10000]
print("PAYMENTS 9000-9999.99:", near)

# 4. Duplicates
inv = collections.Counter((row[2], row[3]) for _, row in rows)
dups = {k:v for k,v in inv.items() if v>1}
print("\nDUP (SUPPLIER, INVOICE):", dups)
full = collections.Counter((row[2], row[3], row[6]) for _, row in rows)
fdups = {k:v for k,v in full.items() if v>1}
print("DUP (SUPPLIER, INVOICE, AMT):", fdups)
idc = collections.Counter(ids)
print("DUP IDS:", {k:v for k,v in idc.items() if v>1})

# supplier prefix mapping
sup_prefix = collections.defaultdict(set)
for _, row in rows:
    m = re.match(r'^([A-Z]{2,4})', row[3])
    if m: sup_prefix[row[2]].add(m.group(1))
multi = {k:v for k,v in sup_prefix.items() if len(v)>1}
print("\nSUPPLIERS WITH MULTIPLE INV PREFIXES:", multi)

# invoice prefix not matching any known supplier's usual prefix
# build prefix->suppliers map
prefix_sup = collections.defaultdict(set)
for sup, pref in sup_prefix.items():
    for p in pref: prefix_sup[p].add(sup)
mismatches = []
for _, row in rows:
    m = re.match(r'^([A-Z]+)', row[3])
    p = m.group(1) if m else None
    if p and row[2] not in prefix_sup.get(p, set()):
        mismatches.append((row[0], row[1], row[2], row[3]))
print("INVOICE PREFIX MISMATCHES (prefix maps to other suppliers):", mismatches[:30], "count:", len(mismatches))

# 6. cost centres & categories
ccs = collections.Counter(row[4] for _, row in rows)
cats = collections.Counter(row[5] for _, row in rows)
print("\nCOST CENTRES:", dict(ccs))
print("CATEGORIES:", dict(cats))

# supplier name vs prefix plausibility (first letters)
def initials(name):
    words = name.replace('LLP','').replace('Ltd','').replace('&','').strip()
    words = re.split(r'\s+', words)
    ws = [w for w in words if w.isalpha()]
    return ''.join(w[0].upper() for w in ws[:3])
mism = []
for _, row in rows:
    m = re.match(r'^([A-Z]+)\d*', row[3])
    if m and initials(row[2]) not in (m.group(1),) and m.group(1) != initials(row[2]):
        # allow partial: check whether prefix equals initials
        pass
# more useful: list distinct suppliers and their prefixes
suppl = sorted(set(row[2] for _, row in rows))
print("\nNUM DISTINCT SUPPLIERS:", len(suppl))
for s in suppl:
    print(f"  {s:35s} initials={initials(s):5s} prefixes={sorted(sup_prefix[s])}")
