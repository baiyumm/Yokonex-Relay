"""DDNet 20.3 client demo reader for 0.6 snapshots.
Independent Python implementation. Huffman frequencies adapted from
https://github.com/ddnet/ddnet/blob/20.3/src/engine/shared/huffman.cpp
Teeworlds Copyright (C) 2007-2014 Magnus Auvinen
DDRace    Copyright (C) 2010-2011 Shereef Marzouk
DDNet     Copyright (C)           Dennis Felsing

This software is provided 'as-is', without any express or implied
warranty.  In no event will the authors be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
  claim that you wrote the original software. If you use this software
  in a product, an acknowledgment in the product documentation would be
  appreciated but is not required.
2. Altered source versions must be plainly marked as such, and must not be
  misrepresented as being the original software.
3. This notice may not be removed or altered from any source distribution.
"""
import struct
import zlib
from functools import lru_cache

FREQUENCIES = (
    1 << 30, 4545, 2657, 431, 1950, 919, 444, 482, 2244, 617, 838, 542, 715, 1814, 304, 240, 754, 212, 647, 186,
    283, 131, 146, 166, 543, 164, 167, 136, 179, 859, 363, 113, 157, 154, 204, 108, 137, 180, 202, 176,
    872, 404, 168, 134, 151, 111, 113, 109, 120, 126, 129, 100, 41, 20, 16, 22, 18, 18, 17, 19,
    16, 37, 13, 21, 362, 166, 99, 78, 95, 88, 81, 70, 83, 284, 91, 187, 77, 68, 52, 68,
    59, 66, 61, 638, 71, 157, 50, 46, 69, 43, 11, 24, 13, 19, 10, 12, 12, 20, 14, 9,
    20, 20, 10, 10, 15, 15, 12, 12, 7, 19, 15, 14, 13, 18, 35, 19, 17, 14, 8, 5,
    15, 17, 9, 15, 14, 18, 8, 10, 2173, 134, 157, 68, 188, 60, 170, 60, 194, 62, 175, 71,
    148, 67, 167, 78, 211, 67, 156, 69, 1674, 90, 174, 53, 147, 89, 181, 51, 174, 63, 163, 80,
    167, 94, 128, 122, 223, 153, 218, 77, 200, 110, 190, 73, 174, 69, 145, 66, 277, 143, 141, 60,
    136, 53, 180, 57, 142, 57, 158, 61, 166, 112, 152, 92, 26, 22, 21, 28, 20, 26, 30, 21,
    32, 27, 20, 17, 23, 21, 30, 22, 22, 21, 27, 25, 17, 27, 23, 18, 39, 26, 15, 21,
    12, 18, 18, 27, 20, 18, 15, 19, 11, 17, 33, 12, 18, 15, 19, 18, 16, 26, 17, 18,
    9, 10, 25, 22, 22, 17, 20, 16, 6, 16, 15, 20, 14, 18, 24, 335, 1)
SIZES = (0,10,6,5,4,3,8,4,15,22,5,17,3,2,2,2,2,3,3,3,3)
CHARACTER_UUID = struct.unpack(">4i", bytes.fromhex("76ce455bf9eb3a48add7e04b941d045c"))


@lru_cache(maxsize=1)
def huffman():
    nodes = list(zip(FREQUENCIES, range(257)))
    while len(nodes)>1:
        nodes.sort(key=lambda item: -item[0])
        a, left = nodes.pop()
        b, right = nodes.pop()
        nodes.append((a+b, (left,right)))
    return nodes[0][1]


def unpack(chunk):
    root = node = huffman()
    result = []
    shift = value = 0
    for byte in chunk:
        for _ in range(8):
            node = node[byte & 1]
            byte >>= 1
            if not isinstance(node,int):
                continue
            if node==256:
                if shift:
                    raise ValueError("partial integer")
                return result
            if not shift:
                negative = node & 64
                value = node & 63
                shift = 6
            else:
                value |= (node & 127) << shift
                shift += 7
            if not node & 128:
                result.append(~value if negative else value)
                shift = 0
            if shift>27 or len(result)>16384:
                raise ValueError("invalid demo data")
            node = root
    raise ValueError("partial chunk")


def snapshot(data):
    size, count = data[:2]
    if not 0<=count<=4096 or len(data)!=2+count+size//4:
        raise ValueError("invalid snapshot")
    offsets = data[2:2+count]+[size]
    result = {}
    for a,b in zip(offsets,offsets[1:]):
        if not 0<=a<b<=size or a%4 or b%4:
            raise ValueError("invalid offsets")
        i = 2+count+a//4
        result[data[i]] = data[i+1:2+count+b//4]
    return result


def delta(old, data):
    deleted, updates, _ = data[:3]
    if not 0<=deleted<=len(data)-3 or not 0<=updates<=4096:
        raise ValueError("invalid delta")
    pos = 3+deleted
    result = old.copy()
    for key in data[3:pos]:
        result.pop(key,None)
    for _ in range(updates):
        kind, cid = data[pos:pos+2]
        pos += 2
        n = SIZES[kind] if 0<kind<len(SIZES) else 0
        if not n:
            n = data[pos]
            pos += 1
        if not 0<=n<=len(data)-pos or not 0<=kind<=32767 or not 0<=cid<=65535:
            raise ValueError("invalid item")
        key = kind<<16 | cid
        values = data[pos:pos+n]
        if key in old:
            if len(old[key])!=n:
                raise ValueError("changed item size")
            values = [((a+b+2**31)%2**32)-2**31 for a,b in zip(old[key],values)]
        result[key] = values
        pos += n
    if pos!=len(data):
        raise ValueError("trailing data")
    return result


def chunks(buf):
    pos = 0
    while pos<len(buf):
        flag = buf[pos]
        pos += 1
        if flag & 128:
            if flag & 32:
                yield pos, 0, flag & 31
            else:
                if pos+4>len(buf):return
                pos += 4
                yield pos, -1, int.from_bytes(buf[pos-4:pos],"big")
            continue
        n = flag & 31
        if n>=30:
            extra = n-29
            if pos+extra>len(buf):return
            n = int.from_bytes(buf[pos:pos+extra],"little")
            pos += extra
        if pos+n>len(buf):return
        pos += n
        yield pos, flag>>5, buf[pos-n:pos]


def portals(file, size, base_offset=484):
    """Only decode the embedded map's teleport layer."""
    if size<36:return {}
    def read(offset, count):
        if not 0<=offset<=offset+count<=size:
            raise ValueError("map offsets")
        file.seek(base_offset+offset)
        return file.read(count)
    magic, ver, _, _, types, items, blocks, length, _ = struct.unpack("<4s8i",read(0,36))
    if magic!=b"DATA" or ver!=4 or not 0<=types<=4096 or not 0<=items<=65536 or not 0<blocks<=65536:
        return {}
    table = 36+12*types
    offsets = struct.unpack(f"<{items+blocks}i",read(table,4*(items+blocks)))
    base = table+4*items+8*blocks
    for offset in offsets[:items]:
        if offset<0 or offset+72>length:continue
        layer = struct.unpack("<18i",read(base+offset,72))
        if layer[0]>>16!=5 or layer[3]!=2 or not layer[8]&2:continue
        w,h = layer[6:8]
        index = struct.unpack("<i",read(base+offset+(80 if layer[5]>=3 else 68),4))[0]
        if not (0<=index<blocks and w>0 and h>0 and w*h<=8000000):continue
        start = base+length+offsets[items+index]
        end = base+length+offsets[items+index+1] if index+1<blocks else size
        raw = zlib.decompressobj().decompress(read(start,min(end-start,16000000)),2*w*h+1)
        if len(raw)!=2*w*h:continue
        return {(i%w,i//w):(kind,raw[2*i]) for i,kind in enumerate(raw[1::2])
                if kind in (10,26,27,30,31,63)}
    return {}
