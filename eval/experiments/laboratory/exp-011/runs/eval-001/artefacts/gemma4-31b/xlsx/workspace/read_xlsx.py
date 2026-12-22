import zipfile
import xml.etree.ElementTree as ET
import re

def read_xlsx(file_path):
    with zipfile.ZipFile(file_path, 'r') as z:
        shared_strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            with z.open('xl/sharedStrings.xml') as f:
                tree = ET.parse(f)
                root = tree.getroot()
                for t in root.iter():
                    if t.tag.endswith('t'):
                        shared_strings.append(t.text if t.text else "")

        sheets = [f for f in z.namelist() if f.startswith('xl/worksheets/sheet') and f.endswith('.xml')]
        sheets.sort()
        
        for sheet_path in sheets:
            print(f"--- {sheet_path} ---")
            with z.open(sheet_path) as f:
                tree = ET.parse(f)
                root = tree.getroot()
                
                data = {}
                for cell in root.iter():
                    if cell.tag.endswith('c'):
                        ref = cell.get('r')
                        # Look for the value element <v>
                        # Use find with a wildcard for namespace
                        val_node = None
                        for child in cell:
                            if child.tag.endswith('v'):
                                val_node = child
                                break
                        
                        if val_node is not None:
                            val = val_node.text
                            t = cell.get('t')
                            if t == 's' and val is not None:
                                try:
                                    val = shared_strings[int(val)]
                                except (ValueError, IndexError):
                                    val = str(val)
                            data[ref] = str(val) if val is not None else ""
                
                if not data:
                    continue
                
                all_refs = data.keys()
                max_row = max(int(re.match(r"([A-Z]+)([0-9]+)", ref).group(2)) for ref in all_refs)
                
                cols = sorted(list(set(re.match(r"([A-Z]+)([0-9]+)", ref).group(1) for ref in all_refs)))
                def col_to_int(col):
                    res = 0
                    for char in col:
                        res = res * 26 + (ord(char) - ord('A') + 1)
                    return res
                sorted_cols = sorted(cols, key=col_to_int)
                
                for r in range(1, max_row + 1):
                    row_data = []
                    for c in sorted_cols:
                        row_data.append(data.get(f"{c}{r}", ""))
                    print("\t".join(row_data))

read_xlsx('/documents/document.xlsx')
