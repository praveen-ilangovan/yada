import csv, datetime, collections

rows = []
with open('/documents/register.csv', newline='') as f:
    r = csv.reader(f); next(r)
    for row in r:
        d, m, y = row[1].split('/')
        dt = datetime.date(int(y), int(m), int(d))
        amt = float(row[6].replace('"','').replace(',',''))
        rows.append(dict(pid=row[0], dt=dt, sup=row[2], inv=row[3], cc=row[4], cat=row[5], amt=amt))

# ID gap analysis
ids = [int(r['pid'].split('-')[1]) for r in rows]
missing = [i for i in range(min(ids), max(ids)+1) if i not in set(ids)]
print("MISSING IDS:", [f"PAY-{i:05d}" for i in missing])
print("MIN/MAX ID:", f"PAY-{min(ids):05d}", f"PAY-{max(ids):05d}", "COUNT:", len(ids))

# weekend payments
we = [(r['pid'], str(r['dt']), r['dt'].strftime('%A'), r['sup'], r['amt']) for r in rows if r['dt'].weekday() >= 5]
print("\nWEEKEND PAYMENTS:")
for w in we: print("  ", w)

# split-purchase check: same supplier, within 14 days, both <10000, sum >=10000
by_sup = collections.defaultdict(list)
for r in rows:
    by_sup[r['sup']].append(r)
print("\nSPLIT-PURCHASE CANDIDATES (same supplier, <=14 days apart, each <10k, sum >=10k):")
for sup, rs in sorted(by_sup.items()):
    rs.sort(key=lambda x: x['dt'])
    for i in range(len(rs)):
        for j in range(i+1, len(rs)):
            a, b = rs[i], rs[j]
            if (b['dt'] - a['dt']).days > 14: break
            if a['amt'] < 10000 and b['amt'] < 10000 and a['amt'] + b['amt'] >= 10000:
                print(f"  {a['pid']} {a['dt']} {a['cc']} {a['cat']} {a['amt']:>9.2f} + {b['pid']} {b['dt']} {b['cc']} {b['cat']} {b['amt']:>9.2f} = {a['amt']+b['amt']:>9.2f}  [{sup}]")

# also check same-day duplicate supplier/cost-centre/category pairs (possible duplicate entries)
same = collections.Counter((r['sup'], r['cc'], r['cat'], str(r['dt'])) for r in rows)
print("\nSAME DAY+SUPPLIER+CC+CATEGORY (potential duplicates):")
for k, v in same.items():
    if v > 1:
        print("  ", k, "x", v)
        for r in rows:
            if (r['sup'], r['cc'], r['cat'], str(r['dt'])) == k:
                print("     ", r['pid'], r['inv'], r['amt'])
