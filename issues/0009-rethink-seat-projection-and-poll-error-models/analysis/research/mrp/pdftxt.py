"""Crude PDF text extractor (stdlib only): inflate streams, pull strings from TJ/Tj operators."""
import re, sys, zlib
data = open(sys.argv[1], 'rb').read()
out = []
for m in re.finditer(rb'stream\r?\n(.*?)endstream', data, re.S):
    try:
        s = zlib.decompress(m.group(1))
    except Exception:
        continue
    if b'BT' not in s:
        continue
    for blk in re.findall(rb'BT(.*?)ET', s, re.S):
        parts = []
        for arr in re.findall(rb'\[(.*?)\]\s*TJ|\((.*?)\)\s*Tj', blk, re.S):
            a = arr[0] or b'(' + arr[1] + b')'
            for piece, kern in re.findall(rb'\(((?:\\.|[^\\)])*)\)|(-?\d+\.?\d*)', a):
                if piece:
                    parts.append(piece.decode('latin-1'))
                elif kern and float(kern) < -200:
                    parts.append(' ')
        out.append(''.join(parts))
print('\n'.join(out))
