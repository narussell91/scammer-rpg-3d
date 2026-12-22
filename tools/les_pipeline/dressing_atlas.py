"""Original 256px pixel-art prop/sign atlas. No font or photo dependency."""
import struct,zlib
# 5x7 bitmap lettering authored for this study.
FONT={
"A":["01110","10001","10001","11111","10001","10001","10001"],
"C":["01111","10000","10000","10000","10000","10000","01111"],
"D":["11110","10001","10001","10001","10001","10001","11110"],
"E":["11111","10000","10000","11110","10000","10000","11111"],
"F":["11111","10000","10000","11110","10000","10000","10000"],
"G":["01111","10000","10000","10111","10001","10001","01111"],
"I":["11111","00100","00100","00100","00100","00100","11111"],
"L":["10000","10000","10000","10000","10000","10000","11111"],
"O":["01110","10001","10001","10001","10001","10001","01110"],
"R":["11110","10001","10001","11110","10100","10010","10001"],
"S":["01111","10000","10000","01110","00001","00001","11110"],
"T":["11111","00100","00100","00100","00100","00100","00100"],
"Y":["10001","10001","01010","00100","00100","00100","00100"],
}
SIGN_COLORS={"DELI":((54,76,60),(229,218,169)),"TAILOR":((42,56,51),(224,220,196)),"CAFE":((74,52,37),(230,198,145)),"RECORDS":((38,42,47),(220,199,129)),"GROCERY":((58,50,45),(237,221,184))}
TILES={"AC":(158,154,138),"metal":(84,87,82),"bag":(42,44,40),"cardboard":(145,109,63),"fabric":(107,101,77),"leaf":(64,81,47),"pot":(111,64,46),"red":(135,51,38),"poster":(173,159,126),"paper":(205,195,164),"rubber":(42,43,40),**{k:v[0] for k,v in SIGN_COLORS.items()}}
NAMES=list(TILES)
def pixel(tile,x,y):
    rgb=TILES[tile];noise=(x*13+y*31+x*y*3)%9-4
    if tile in SIGN_COLORS:
        bg,fg=SIGN_COLORS[tile];ix=x-(64-(len(tile)*6-1))//2;iy=y-25
        if 0<=ix<len(tile)*6-1 and 0<=iy<14 and ix%6<5 and FONT[tile[ix//6]][iy//2][ix%6]=="1":rgb=fg
        elif y in (21,42) and 3<x<60:rgb=tuple(max(0,c-13) for c in bg)
    elif tile=="AC":
        if 6<y<57 and 5<x<57:rgb=(63,66,60) if y%5<2 else (134,135,124)
        if x<4 or x>59 or y<4 or y>59:rgb=(108,106,95)
    elif tile=="fabric":
        if (x//8)%2:rgb=(73,76,63)
        noise+=-12 if y>50 else 0
    elif tile=="poster":
        if 5<x<58 and 9<y<27:rgb=(121,49,34)
        elif 8<x<55 and 32<y<55 and y%5<2:rgb=(70,68,57)
    elif tile=="cardboard":
        if x in (29,30,31,32,33):rgb=(179,157,108)
    elif tile=="bag":noise+=(x//9*7+y//8*11)%17-8
    return tuple(max(0,min(255,round((c+noise)/4)*4)) for c in rgb)

def write_atlas(path):
    rows=[]
    for y in range(256):
        row=bytearray([0])
        for x in range(256):
            name=NAMES[(y//64)*4+x//64]
            row.extend(pixel(name,max(2,min(61,x%64)),max(2,min(61,y%64))))
        rows.append(bytes(row))
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",256,256,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows),9))+chunk(b"IEND",b""))

def uv(tile,s,t):
    i=NAMES.index(tile); y=2+(1-t)*59
    if tile in SIGN_COLORS:y=20+(1-t)*23
    return ((i%4*64+2+s*59)/256,1-(i//4*64+y)/256)
