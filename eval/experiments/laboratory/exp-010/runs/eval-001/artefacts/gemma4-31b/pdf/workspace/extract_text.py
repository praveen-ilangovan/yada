import zlib
import re
import binascii

def hex_to_text(hex_str):
    try:
        return binascii.unhexlify(hex_str).decode('utf-8', errors='ignore')
    except:
        return hex_str

def extract_streams(filename):
    with open(filename, 'rb') as f:
        data = f.read()

    streams = re.findall(b'stream\r?\n(.*?)\r?\nendstream', data, re.DOTALL)
    
    for i, stream in enumerate(streams):
        try:
            decompressed = zlib.decompress(stream).decode('utf-8', errors='ignore')
            # Find all hex strings in [<...>]
            hex_matches = re.findall(r'\[<([0-9a-fA-F]+)>\]', decompressed)
            for hex_str in hex_matches:
                print(hex_to_text(hex_str))
        except Exception:
            pass

if __name__ == "__main__":
    extract_streams('/documents/document.pdf')
