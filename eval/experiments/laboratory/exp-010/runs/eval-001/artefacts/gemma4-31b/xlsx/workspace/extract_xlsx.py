import zipfile
import xml.etree.ElementTree as ET

def get_shared_strings(zip_file):
    with zip_file.open('xl/sharedStrings.xml') as f:
        tree = ET.parse(f)
        root = tree.getroot()
        # The namespace for xlsx files
        ns = {'main': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        return [node.text for node in root.findall('main:t', ns)]

def get_sheet_data(zip_file, shared_strings):
    with zip_file.open('xl/worksheets/sheet1.xml') as f:
        tree = ET.parse(f)
        root = tree.getroot()
        ns = {'main': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        
        data = []
        current_row = {}
        
        for row in root.findall('.//main:row', ns):
            row_data = {}
            for cell in row.findall('main:c', ns):
                cell_ref = cell.attrib.get('r')
                value_node = cell.find('main:v', ns)
                if value_node is not None:
                    val = value_node.text
                    if cell.attrib.get('t') == 's': # Shared string
                        val = shared_strings[int(val)]
                    row_data[cell_ref] = val
                else:
                    row_data[cell_ref] = None
            data.append(row_data)
        return data

with zipfile.ZipFile('/documents/document.xlsx', 'r') as z:
    shared_strings = get_shared_strings(z)
    sheet_data = get_sheet_data(z, shared_strings)
    
    for row in sheet_data:
        # Sort by cell reference (e.g., A1, B1, C1)
        sorted_cells = sorted(row.items())
        print('\t'.join([str(v) for k, v in sorted_cells]))
