import csv, collections, datetime

rows = []
with open('/documents/register.csv') as f:
    for row in csv.DictReader(f):
        rows.append(row)

def amt(r): return r['Amount (£)'].strip().strip('"').replace(',','')

# same supplier+costcentre+category+amount, different invoice refs (possible duplicate/re-invoice)
g = collections.defaultdict(list)
for r in rows:
    g[(r['Supplier'].strip(), r['Cost centre'].strip(), r['Category'].strip(), amt(r))].append(r)
print("[21] same supplier/CC/category/amount under DIFFERENT invoices or dates:")
for k, v in g.items():
    if len(v) > 1:
        print("   ", k)
        for r in v:
            print("      ", r['Payment ID'], r['Payment date'], r['Invoice reference'])

# rows around the ID gap
print("\n[22] context around the gap (rows 599-603):")
for r in rows[598:603]:
    print("   ", r)

# same amount twice, same supplier, any category (broader)
g2 = collections.defaultdict(list)
for r in rows:
    g2[(r['Supplier'].strip(), amt(r))].append(r)
hits = {k:v for k,v in g2.items() if len(v)>1}
print(f"\n[23] same supplier+amount (any CC/category): {len(hits)} groups")
for k, v in hits.items():
    for r in v: print("   ", r['Payment ID'], r['Payment date'], r['Invoice reference'], r['Category'], r['Cost centre'])

# verify no other repeated (invoice) with different supplier (cross-supplier invoice ref collision)
inv = collections.Counter(r['Invoice reference'].strip() for r in rows)
print("\n[24] invoice refs used more than once overall:", {k:v for k,v in inv.items() if v>1})

# date sanity: day counts per month (spot for impossible dates)
d = [datetime.datetime.strptime(r['Payment date'].strip(), '%d/%m/%Y') for r in rows]
print("[25] date range:", min(d).date(), "->", max(d).date(), "| first date ok:", d[0].date())
