"""Original 2x pixel sprites. Requires Pillow only when rebuilding the strip."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
out=Path(__file__).with_name("YokonexLoot")
ink,deep,violet,lilac,ice,white,gold,amber,rose,pink,mint="#21142f #432d70 #7851b3 #b989ff #c8f6ff #fffcf4 #ffdc85 #bc6947 #e24597 #ff99d1 #57dcdb".split()
strip=Image.new("RGBA",(2090,110))
def poly(c,*points,border=None):d.polygon(points,c,border)
def line(c,w,*points):d.line(points,c,w)
def oval(c,x,y,r,b=None):d.ellipse((x-r,y-r,x+r,y+r),c,b)
def sparkle(x,y,c):
    line(c,1,x-2,y,x+2,y)
    line(c,1,x,y-3,x,y+3)
    oval(white,x,y,1)
def gem(x,y,r=5):
    for a,c in [(r+2,ink),(r+1,gold),(r,amber),(r-1,rose)]:
        poly(c,x,y-a-1,x+a,y,x,y+a+1,x-a,y)
    poly(pink,x,y-r,x,y+1,x-r+1,y)
    line(white,2,x-2,y-1,x,y-3)
    line(deep,1,x+1,y+r-2,x+r-1,y)
def rod(x,y,u,v):
    for w,c in [(7,ink),(5,amber),(3,gold),(1,white)]:line(c,w,x,y,u,v)
for i in range(19):
    im=Image.new("RGBA",(55,55))
    d=ImageDraw.Draw(im)
    if i<3:
        x=[31,20,17][i]
        y=54-x
        rod(7,47,x,y)
        line(deep,3,9,45,x-2,y+2)
        for t in range(11,x-2,4):line(lilac,1,t-1,54-t-1,t+1,54-t+1)
        oval(gold,7,47,3,ink)
        oval(rose,7,47,1)
        if i==0:
            poly(rose,30,23,21,23,9,30,17,29,12,35,28,29,border=ink)
            line(pink,1,15,28,26,24)
            poly(violet,27,23,28,11,33,17,48,5,40,23,44,26,31,27,border=ink)
            poly(ice,29,20,38,9,50,4,45,16,34,25,border=ink)
            poly(lilac,31,23,49,5,44,15,34,24)
            line(white,1,31,19,48,6)
            rod(24,22,32,30)
        elif i==1:
            poly(ice,17,29,26,13,45,8,41,24,27,37,border=ink)
            poly(violet,23,32,44,9,40,23,26,36)
            poly(lilac,25,33,43,11,36,24)
            poly(white,19,29,27,14,43,9,30,17)
            line(deep,2,24,29,32,19,37,16)
            rod(11,25,29,43)
            line(gold,2,11,25,12,19,15,24,30,39,35,42,29,43)
        else:
            poly(ice,14,34,30,23,41,13,48,4,47,14,42,24,31,35,20,42,border=ink)
            poly(violet,17,35,33,23,46,10,41,22,22,39)
            line(lilac,2,20,38,35,26,44,15)
            line(white,1,21,40,35,29,44,18)
            rod(10,30,24,44)
            line(rose,2,9,44,6,35,8,24,5,29,5,36)
        gem(x,y,4)
        sparkle(15,10,gold)
        sparkle(42,38,ice)
    elif i==3:
        for c,p in [(gold,(27,4,36,11,48,13,44,33,38,42,27,50,16,42,10,33,6,13,18,11)),
                    (amber,(27,7,36,14,46,15,42,33,36,41,27,48,17,40,11,31,9,15,18,14)),
                    (deep,(27,10,36,16,43,17,40,31,35,39,27,45,18,38,13,30,11,17,19,16))]:
            poly(c,*p,border=ink)
        poly(violet,27,11,27,44,18,36,14,29,12,18,20,16)
        for sign in (-1,1):
            for j in range(3):
                x=27+sign*(17-2*j)
                poly(ice if j==0 else lilac,x,17+j*6,x-sign*12,23+j*5,x-sign*10,28+j*4,x-sign*4,24+j*5)
        line(gold,2,27,10,27,43)
        gem(27,25,7)
        sparkle(10,10,white)
    elif i==4:
        oval(gold,34,9,6,ink)
        oval(deep,34,9,3)
        rod(31,15,36,17)
        for r,c in [(20,ink),(19,amber),(18,gold),(16,ink),(15,deep),(14,violet)]:oval(c,25,30,r)
        oval(deep,26,31,12)
        import math
        for k in range(12):
            a=k*math.pi/6
            line(gold,1,*[v for r in (14,10 if k%3==0 else 12) for v in (round(25+r*math.cos(a)),round(30+r*math.sin(a)))])
        line(white,2,18,23,25,30,31,19)
        gem(25,30,3)
        sparkle(10,17,white)
        sparkle(43,37,pink)
    elif i==5:
        poly(deep,18,13,36,13,42,27,50,40,39,39,35,46,24,43,15,49,5,43,13,28,border=ink)
        poly(violet,18,16,27,17,20,36,14,46,6,42,14,28)
        poly(lilac,18,17,22,20,11,40,15,26)
        poly(violet,28,19,36,16,39,29,46,38,37,34,33,28,35,43,25,40)
        poly(lilac,31,21,35,18,36,28)
        line(gold,2,6,41,15,46,24,40,34,43,39,36,47,38)
        poly(rose,15,17,14,11,21,5,33,5,40,11,39,18,27,23,border=ink)
        poly(deep,17,13,22,8,32,8,37,13,27,18)
        line(pink,2,15,13,25,17,39,12)
        gem(27,19)
        sparkle(10,24,gold)
        sparkle(43,9,ice)
    elif i==6:
        for x in (11,43):rod(x,10,x,44)
        poly(ice,15,9,39,9,37,19,29,27,37,35,39,44,15,44,17,35,25,27,17,19,border=ink)
        poly(violet,19,11,37,11,35,18,27,26,19,18)
        poly(pink,19,16,35,16,27,25)
        poly(rose,23,19,33,17,27,24)
        poly(lilac,18,42,19,36,27,29,35,36,36,42)
        poly(rose,18,42,27,35,36,42)
        line(gold,1,27,24,27,36)
        for y in (8,46):
            rod(9,y,45,y)
            gem(27,y,3)
        sparkle(42,22,white)
    elif i==7:
        for sign in (-1,1):
            for j in range(10):
                x=27+sign*(19-round(18*(j/9)**2))
                y=6+j*3
                oval(amber,x,y,3,ink)
                oval(gold,x-1,y-1,1)
                if j%3==1:oval(lilac,x,y,2)
            x=27+sign*17
            poly(ice,x,24,x-sign*6,35,27,39,27,31,border=deep)
            poly(lilac,x,29,x-sign*6,39,27,40,27,35)
            poly(white,27,31,27+sign*3,22,27+sign*8,17,27+sign*7,26,27,34,border=deep)
        gem(27,38,9)
        sparkle(11,37,gold)
        sparkle(37,13,white)
    elif i<=9:
        greed=i==8
        low,mid,hi=("#924319","#ffac17","#ffef76") if greed else ("#8b1340","#ed3037","#ff8653")
        if not greed:
            for s in (-1,1):
                poly(rose,27+s*12,26,27+s*22,14,27+s*21,26,27+s*13,36,border=ink)
        oval(ice,27,32,18,deep)
        oval(violet,27,32,16)
        d.rectangle((20,9,34,21),ice,deep)
        d.rectangle((23,11,31,22),violet)
        oval(low,27,33,15)
        d.ellipse((12,22,42,42),mid)
        d.ellipse((13,21,41,28),hi)
        d.rectangle((21,4,33,11),amber,ink)
        d.rectangle((22,5,31,7),gold)
        d.rounded_rectangle((17,10,37,15),2,gold,ink)
        line(white,2,14,30,16,25,19,22)
        if greed:
            oval(amber,28,34,9,ink)
            oval(hi,28,33,8,gold)
            poly(amber,28,27,32,33,28,39,24,33)
            sparkle(40,17,white)
        else:
            poly(low,19,39,17,29,23,32,28,20,31,30,36,26,38,37,33,44,24,44)
            poly(gold,20,36,23,37,28,26,30,35,35,32,34,39,29,43,25,42)
            poly(white,25,40,28,34,30,40,28,42)
        sparkle(10,18,gold)
    elif i==15:  # cauldron
        for x in (15,39):
            oval(amber,x,44,4,ink)
        for x in (8,46):
            oval(gold,x,26,6,ink)
            oval(deep,x,26,3)
        oval(deep,27,30,17,ink)
        oval(violet,25,28,14)
        poly(lilac,13,28,18,23,22,25,17,37,14,34)
        for box,c in [((7,14,47,26),ink),((8,15,46,25),amber),((8,15,46,23),gold),
                      ((10,16,44,22),deep),((12,16,42,21),mint)]:
            d.ellipse(box,c)
        for x,y,r in [(21,16,5),(33,15,3),(29,6,3),(15,8,2)]:
            oval(mint,x,y,r,deep)
            oval(white,x-1,y-1,1)
        line(mint,3,35,20,35,28)
        line(gold,2,11,31,26,40,43,31)
        gem(27,37,4)
        sparkle(43,10,white)
    elif i==16:  # rabbit bank
        for x in (17,37):oval(amber,x,45,4,ink)
        for box,c in [((4,18,47,45),amber),((5,18,45,42),gold),((9,20,40,39),'#ffb83e'),
                      ((28,6,36,26),gold),((38,5,46,26),gold),((26,17,50,38),gold)]:
            d.ellipse(box,c,ink if c!=gold or box[0]!=5 else None)
        for x in (32,42):
            line(amber,3,x,10,x,19)
        for x in (33,44):
            line(ink,2,x,26,x,29)
        line(amber,1,36,31,38,33,40,31)
        line(ink,2,11,24,23,24)
        for r,c in [(8,ink),(7,gold),(5,amber),(4,'#ffb83e')]:oval(c,17,14,r)
        line(white,2,17,11,17,17)
        gem(18,34,4)
        sparkle(7,17,white)
        sparkle(44,40,white)
    elif i==17:  # victory standard
        rod(10,48,22,9)
        poly(amber,21,10,33,10,42,16,51,16,44,24,47,36,35,35,25,30,15,31,border=ink)
        poly(rose,21,12,32,12,41,18,47,18,41,24,44,33,35,32,25,27,17,28)
        poly(pink,21,12,32,12,39,17,29,15,20,16)
        poly('#94234c',18,25,27,24,38,30,43,29,44,33,35,32,25,27,17,28)
        poly(white,23,17,28,22,32,17,34,23,40,21,35,28,25,25)
        gem(22,8,4)
        line(rose,3,16,32,25,32,29,37,38,39)
        sparkle(44,9,gold)
        sparkle(26,43,ice)
    elif i==18:  # notebook and quill
        poly(amber,6,15,30,6,44,38,17,49,6,43,border=ink)
        poly(white,7,38,39,28,42,37,17,46,9,43,border=ink)
        poly('#29417c',5,14,31,5,43,32,15,42,border=ink)
        poly('#5286bb',10,15,29,8,39,30,19,37)
        line(gold,2,10,13,20,39)
        line(gold,1,14,17,28,12,35,28,20,33,14,17)
        gem(23,23,4)
        poly(mint,30,36,30,26,37,16,38,21,41,12,51,6,49,19,45,23,48,23,42,30,36,31,36,34,border=ink)
        line(white,2,27,41,39,25,48,12)
        sparkle(40,8,gold)
        sparkle(9,29,white)
    else:
        low,mid,hi=[
            ("#9c372e","#fc7032","#ffc660"),("#5559ae","#c5d4ff","#f5ffff"),
            ("#8f1e72","#fc53be","#ffbef0"),("#1c47ae","#348afa","#74ecff"),
            ("#096751","#26c481","#a6ff90")][i-10]
        # A faceted bottle with a distinct crest on each label.
        poly(deep,18,11,36,11,36,17,47,27,42,44,35,50,19,50,12,44,7,27,18,17)
        poly(ice,20,12,34,12,34,18,45,28,40,43,34,48,20,48,14,43,9,28,20,18)
        poly(low,12,28,20,21,34,21,42,28,38,42,33,46,21,46,16,42)
        poly(mid,13,28,22,25,32,25,41,28,36,39,27,43,18,39)
        poly(hi,13,27,20,21,34,21,41,27,30,25,23,27)
        line(white,2,13,25,19,19)
        d.rectangle((21,4,33,10),amber,ink)
        d.rectangle((22,5,30,6),gold)
        d.rounded_rectangle((17,9,37,14),2,gold,ink)
        d.rectangle((20,10,27,11),white)
        if i==10:
            oval(low,27,33,10)
            poly(white,18,29,36,29,32,36,30,31,27,36,24,31,22,36)
            d.ellipse((22,37,32,41),rose)
        elif i==11:
            poly(gold,16,27,23,32,27,23,31,32,38,27,35,39,19,39,border=deep)
            gem(27,35,3)
            d.ellipse((12,1,42,8),None,gold,2)
        elif i==12:
            for x in (23,31):oval(low,x,31,6)
            poly(low,17,32,37,32,27,43)
            for x in (23,31):oval(white,x,31,4)
            poly(white,19,31,35,31,27,40)
            oval(rose,23,30,1)
        elif i==13:
            oval(hi,26,33,10,deep)
            oval(mid,30,29,8)
            sparkle(34,30,white)
        else:
            poly(white,14,33,22,27,32,27,40,33,32,39,22,39,border=deep)
            oval(mid,27,33,6,ink)
            poly(ink,27,27,30,33,27,39,24,33)
            oval(white,25,31,1)
        sparkle(43,18,hi)
        sparkle(10,40,white)
    mask=im.getchannel("A").filter(ImageFilter.MaxFilter(3))
    tile=Image.new("RGBA",im.size,ink)
    tile.putalpha(mask)
    tile.alpha_composite(im)
    strip.paste(tile.resize((110,110),Image.Resampling.NEAREST),(110*i,0))
strip.save(out/"Items.png")
strip.crop((770,0,880,110)).save(out/"Thumbnail.png")
