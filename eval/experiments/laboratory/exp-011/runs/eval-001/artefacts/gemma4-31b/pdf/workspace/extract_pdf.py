import zlib
import re

def decode_hex(hex_str):
    try:
        return bytes.fromhex(hex_str).decode('utf-8', errors='replace')
    except:
        return hex_str

def extract_text(pdf_path):
    with open(pdf_path, 'rb') as f:
        data = f.read()

    streams = re.findall(b'stream\r?\n(.*?)\r?\nendstream', data, re.DOTALL)
    
    full_text = []
    for stream in streams:
        try:
            decompressed = zlib.decompress(stream).decode('utf-8', errors='replace')
            # Find all hex strings inside [<...>]
            hex_matches = re.findall(r'\[<([0-9a-fA-F]+)>\]', decompressed)
            for match in hex_matches:
                full_text.append(decode_hex(match))
        except Exception:
            pass
    
    return "\n".join(full_text)

if __name__ == "__main__":
    text = extract_text('/documents/document.pdf')
    print(text)
