import csv, re, collections
rows=[]
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f): rows.append(row)
def pamt(s): return float(s.replace(',',''))

# all same supplier same day pairs (split-payment candidates)
byday=collections.defaultdict(list)
for r in rows: byday[(r['Supplier'],r['Payment date'])].append(r)
print("== same supplier, same date, multiple payments ==")
for k,l in byday.items():
    if len(l)>1:
        print(k, [(r['Payment ID'],r['Invoice reference'],r['Amount (£)']) for r in l])

print()
print("== PAY-00990 / PAY-00991 detail ==")
for r in rows:
    if r['Payment ID'] in ('PAY-00989','PAY-00990','PAY-00991','PAY-00992'): print(r)

# any field blank
print()
print("== blank fields ==")
for r in rows:
    for k,v in r.items():
        if v is None or v.strip()=='' : print(r['Payment ID'],k)

# invoice reference format check
print()
print("== invoice ref format anomalies ==")
for r in rows:
    if not re.fullmatch(r'[A-Za-z]{3}\d{2}-\d{4}',r['Invoice reference']):
        print(r['Payment ID'],repr(r['Invoice reference']))

# cost centre format check
print("== cost centre format anomalies ==")
for r in rows:
    if not re.fullmatch(r'CC-\d{2} [A-Za-z ]+',r['Cost centre']):
        print(r['Payment ID'],repr(r['Cost centre']))

# supplier name anomalies: lowercase, missing 'Ltd' variants, punctuation
sups=sorted(set(r['Supplier'] for r in rows))
print()
print("== supplier list ==")
for s in sups: print("  ",s)

# total
print()
print("total paid:", round(sum(pamt(r['Amount (£)']) for r in rows),2))

# month counts to sanity check recurring monthly suppliers
