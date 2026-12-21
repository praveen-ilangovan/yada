import csv
from collections import defaultdict

supplier_data = defaultdict(set)

with open('/documents/register.csv', mode='r') as f:
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        supplier = row[2]
        cost_centre = row[4]
        category = row[5]
        supplier_data[supplier].add((cost_centre, category))

for supplier, data in supplier_data.items():
    if len(data) > 1:
        # This just means they have multiple types of services.
        # Let's check if they have the same category but different cost centres.
        categories = defaultdict(set)
        for cc, cat in data:
            categories[cat].add(cc)
        
        for cat, ccs in categories.items():
            if len(ccs) > 1:
                print(f"Supplier {supplier} has category {cat} in multiple cost centres: {ccs}")

        # Let's check if they have the same cost centre but different categories.
        cost_centres = defaultdict(set)
        for cc, cat in data:
            cost_centres[cc].add(cat)
            
        for cc, cats in cost_centres.items():
            if len(cats) > 1:
                # This is common, a supplier can provide different services to one department.
                pass
