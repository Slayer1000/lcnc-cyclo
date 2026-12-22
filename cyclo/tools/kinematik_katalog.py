#!/usr/bin/env python3
"""Kinematik-Katalog als PDF (Deutsch und Englisch).

    python3 tools/kinematik_katalog.py               # beide Sprachen
    python3 tools/kinematik_katalog.py --lang en     # nur Englisch

Zeichnet alle Maschinenkinematiken aus dem Namensschema (F/D/FD, 4/5/6 Achsen) als schematische 3D-Bilder
(Vektorgrafik, eigene einfache Geometrie: Quader, Zylinder, Drehpfeile A rot / B grün / C blau) und legt sie mit
Kurzname, Aufbau und der LinuxCNC-Kinematik der passenden Simulationsmaschine (aus ``configs/sim/cyclo``) ab.
Ergebnis: ``configs/sim/cyclo/Kinematiken_DE.pdf`` und ``…_ENG.pdf``. Braucht nur reportlab.
"""

from __future__ import annotations

import argparse
import datetime
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.dirname(ROOT)
CFG = os.path.join(REPO, "configs", "sim", "cyclo")


# ---------- Vektor-Helfer ----------
def add(a,b): return (a[0]+b[0],a[1]+b[1],a[2]+b[2])
def sub(a,b): return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
def mul(a,s): return (a[0]*s,a[1]*s,a[2]*s)
def dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a):
    l=math.sqrt(dot(a,a)); return (a[0]/l,a[1]/l,a[2]/l)
def perp(n):
    t=(0,0,1) if abs(n[2])<0.9 else (1,0,0)
    e1=norm(cross(n,t)); e2=cross(n,e1); return e1,e2

# ---------- Kamera ----------
D=norm((0.45,-0.8,0.5)); R=norm(cross((0,0,1),D)); U=cross(D,R)
L=norm((0.35,-0.45,0.85))
def P(p): return (dot(p,R), -dot(p,U))

COL={'body':(112,128,144),'head':(206,213,220),'table':(58,64,71),'rot':(84,96,110),
     'tool':(232,170,60),'holder':(70,76,84),'work':(170,178,188),'plate':(96,112,128)}
AX={'A':'#d6453d','B':'#2f9e57','C':'#2f6fd6','X':'#d6453d','Y':'#2f9e57','Z':'#2f6fd6'}

def shade(c,n):
    f=0.55+0.45*max(0,dot(n,L))
    return '#%02x%02x%02x'%tuple(min(255,int(v*f)) for v in c)

class Scene:
    def __init__(s): s.faces=[]; s.over=[]; s.pts=[]
    def face(s,pts,col,n=None):
        if n is None:
            n=norm(cross(sub(pts[1],pts[0]),sub(pts[2],pts[0])))
        if dot(n,D)<=1e-6: return
        c=mul(pts[0],0);
        for p in pts: c=add(c,p)
        c=mul(c,1/len(pts))
        s.faces.append((dot(c,D),[P(p) for p in pts],shade(col,n)))
        s.pts+= [P(p) for p in pts]
    # orientierter Quader: Mittelpunkt, Halbmaße, Achsen
    def box(s,c,h,col,ax=((1,0,0),(0,1,0),(0,0,1))):
        u,v,w=ax
        def V(i,j,k): return add(c,add(mul(u,i*h[0]),add(mul(v,j*h[1]),mul(w,k*h[2]))))
        F=[((1,0,0),[V(1,-1,-1),V(1,1,-1),V(1,1,1),V(1,-1,1)]),
           ((-1,0,0),[V(-1,-1,-1),V(-1,-1,1),V(-1,1,1),V(-1,1,-1)]),
           ((0,1,0),[V(-1,1,-1),V(-1,1,1),V(1,1,1),V(1,1,-1)]),
           ((0,-1,0),[V(-1,-1,-1),V(1,-1,-1),V(1,-1,1),V(-1,-1,1)]),
           ((0,0,1),[V(-1,-1,1),V(1,-1,1),V(1,1,1),V(-1,1,1)]),
           ((0,0,-1),[V(-1,-1,-1),V(-1,1,-1),V(1,1,-1),V(1,-1,-1)])]
        for (a,b,cc),pts in F:
            n=add(mul(u,a),add(mul(v,b),mul(w,cc)))
            s.face(pts,col,n)
    def boxr(s,lo,hi,col):
        c=mul(add(lo,hi),0.5); h=mul(sub(hi,lo),0.5); s.box(c,h,col)
    def cyl(s,p0,p1,r,col,n=36,capcol=None):
        a=norm(sub(p1,p0)); e1,e2=perp(a)
        ring=lambda p:[add(p,add(mul(e1,r*math.cos(2*math.pi*i/n)),mul(e2,r*math.sin(2*math.pi*i/n)))) for i in range(n)]
        r0,r1=ring(p0),ring(p1)
        for i in range(n):
            j=(i+1)%n
            mid=(2*math.pi*(i+.5)/n)
            nn=add(mul(e1,math.cos(mid)),mul(e2,math.sin(mid)))
            s.face([r0[i],r0[j],r1[j],r1[i]],col,nn)
        s.face(r1,capcol or col,a)
        s.face(list(reversed(r0)),capcol or col,mul(a,-1))
    def tool(s,tip,up=(0,0,1),L1=26,cutter=(232,170,60)):
        up=norm(up)
        s.cyl(tip,add(tip,mul(up,L1)),3.2,cutter,n=16)
        s.cyl(add(tip,mul(up,L1)),add(tip,mul(up,L1+13)),8,COL['holder'],n=24)
    # Drehpfeil
    def arc(s,c,axis,r,t0,t1,letter,e1=None,lab=None,both=True):
        axis=norm(axis)
        if e1 is None: e1,e2=perp(axis)
        else: e1=norm(e1); e2=cross(axis,e1)
        N=40; pts=[]
        for i in range(N+1):
            t=math.radians(t0+(t1-t0)*i/N)
            pts.append(P(add(c,add(mul(e1,r*math.cos(t)),mul(e2,r*math.sin(t))))))
        s.pts+=pts
        s.over.append(('arc',pts,AX[letter],both))
        # Beschriftung
        tm=math.radians((t0+t1)/2)
        lp=add(c,add(mul(e1,(r+16)*math.cos(tm)),mul(e2,(r+16)*math.sin(tm))))
        if lab: lp=lab
        s.over.append(('txt',P(lp),letter,AX[letter]))
        s.pts.append(P(lp))
    def axisline(s,c,axis,l,letter):
        a=norm(axis)
        p0=P(sub(c,mul(a,l))); p1=P(add(c,mul(a,l)))
        s.over.insert(0,('dash',p0,p1,AX[letter])); s.pts+=[p0,p1]
    def triad(s,o,ax=(('X',(1,0,0)),('Y',(0,1,0)),('Z',(0,0,1))),l=34):
        for name,v in ax:
            p1=add(o,mul(v,l))
            s.over.append(('vec',P(o),P(p1),AX[name[0]] if name[0] in AX else '#555',name))
            s.pts.append(P(p1))
    def badge(s,text):
        s.over.append(('badge',text))


    def drawing(s, w, h, badge='Drehen'):
        """Als reportlab-Drawing (Vektor), eingepasst in w x h Punkt."""
        from reportlab.graphics.shapes import Circle, Drawing, Group, Line, PolyLine, Polygon, Rect, String
        from reportlab.lib.colors import HexColor, white
        xs = [p[0] for p in s.pts]; ys = [p[1] for p in s.pts]
        x0, x1, y0, y1 = min(xs) - 12, max(xs) + 12, min(ys) - 12, max(ys) + 12
        k = min(w / (x1 - x0), h / (y1 - y0))
        ox = (w - (x1 - x0) * k) / 2; oy = (h - (y1 - y0) * k) / 2

        def T(p):
            return ox + (p[0] - x0) * k, h - oy - (p[1] - y0) * k

        def flat(pts):
            out = []
            for p in pts:
                out += list(T(p))
            return out
        d = Drawing(w, h)
        for _dep, pts, c in sorted(s.faces, key=lambda f: f[0]):
            col = HexColor(c)
            d.add(Polygon(flat(pts), fillColor=col, strokeColor=col, strokeWidth=0.3, strokeLineJoin=1))

        def head(p, q, col):
            dx, dy = p[0] - q[0], p[1] - q[1]; l = math.hypot(dx, dy) or 1; dx /= l; dy /= l
            a = (p[0] + dx * 7, p[1] + dy * 7); b = (p[0] - dy * 6, p[1] + dx * 6); c = (p[0] + dy * 6, p[1] - dx * 6)
            d.add(Polygon(flat([a, b, c]), fillColor=HexColor(col), strokeColor=None))
        for o in s.over:
            if o[0] == 'dash':
                (a, b), (c2, e) = T(o[1]), T(o[2])
                d.add(Line(a, b, c2, e, strokeColor=HexColor(o[3]), strokeWidth=0.6, strokeDashArray=[3, 2.5]))
            elif o[0] == 'arc':
                pts, col, both = o[1], o[2], o[3]
                d.add(PolyLine(flat(pts), strokeColor=white, strokeWidth=3.6 * k * 1.4, strokeLineCap=1))
                d.add(PolyLine(flat(pts), strokeColor=HexColor(col), strokeWidth=3.6 * k, strokeLineCap=1))
                head(pts[-1], pts[-3], col)
                if both:
                    head(pts[0], pts[2], col)
            elif o[0] == 'vec':
                p, q, col, name = o[1], o[2], o[3], o[4]
                (a, b), (c2, e) = T(p), T(q)
                d.add(Line(a, b, c2, e, strokeColor=HexColor(col), strokeWidth=2.4 * k))
                head(q, p, col)
                dx, dy = q[0] - p[0], q[1] - p[1]; l = math.hypot(dx, dy) or 1
                tx, ty = T((q[0] + dx / l * 12, q[1] + dy / l * 12))
                d.add(String(tx, ty - 2.6, name, fontName='DVB', fontSize=7, fillColor=HexColor(col), textAnchor='middle'))
            elif o[0] == 'txt':
                (tx, ty), t, col = T(o[1]), o[2], o[3]
                d.add(Circle(tx, ty, 5.6, fillColor=white, strokeColor=None))
                d.add(String(tx, ty - 3.6, t, fontName='DVB', fontSize=10, fillColor=HexColor(col), textAnchor='middle'))
            elif o[0] == 'badge':
                bx, by = ox + 2, h - oy - 14
                d.add(Rect(bx, by, 40, 12, rx=6, ry=6, fillColor=HexColor('#e8aa3c'), strokeColor=None))
                d.add(String(bx + 20, by + 3.4, badge, fontName='DVB', fontSize=6.5, fillColor=HexColor('#1d2228'),
                             textAnchor='middle'))
        return d

    def svg(s):
        xs=[p[0] for p in s.pts]; ys=[p[1] for p in s.pts]
        x0,x1,y0,y1=min(xs)-14,max(xs)+14,min(ys)-14,max(ys)+14
        out=[f'<svg viewBox="{x0:.0f} {y0:.0f} {x1-x0:.0f} {y1-y0:.0f}" xmlns="http://www.w3.org/2000/svg">']
        for d,pts,c in sorted(s.faces,key=lambda f:f[0]):
            out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="0.6" stroke-linejoin="round"/>'%(' '.join('%.1f,%.1f'%p for p in pts),c,c))
        def head(p,q,col):
            dx,dy=p[0]-q[0],p[1]-q[1]; l=math.hypot(dx,dy) or 1; dx/=l; dy/=l
            a=(p[0]+dx*7,p[1]+dy*7); b=(p[0]-dy*6,p[1]+dx*6); c=(p[0]+dy*6,p[1]-dx*6)
            return '<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="%s"/>'%(a+b+c+(col,))
        for o in s.over:
            if o[0]=='dash':
                out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.2" stroke-dasharray="5 4" opacity=".85"/>'%(o[1]+o[2]+(o[3],)))
            elif o[0]=='arc':
                pts,col,both=o[1],o[2],o[3]
                out.append('<polyline points="%s" fill="none" stroke="white" stroke-width="7" stroke-linecap="round" opacity=".8"/>'%' '.join('%.1f,%.1f'%p for p in pts))
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="3.6" stroke-linecap="round"/>'%(' '.join('%.1f,%.1f'%p for p in pts),col))
                out.append(head(pts[-1],pts[-3],col))
                if both: out.append(head(pts[0],pts[2],col))
            elif o[0]=='vec':
                p,q,col,name=o[1],o[2],o[3],o[4]
                out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2.4"/>'%(p+q+(col,)))
                out.append(head(q,p,col))
                dx,dy=q[0]-p[0],q[1]-p[1]; l=math.hypot(dx,dy) or 1
                out.append('<text x="%.1f" y="%.1f" font-size="11" font-weight="700" fill="%s" text-anchor="middle" dominant-baseline="middle">%s</text>'%(q[0]+dx/l*12,q[1]+dy/l*12,col,name))
            elif o[0]=='txt':
                p,t,col=o[1],o[2],o[3]
                out.append('<text x="%.1f" y="%.1f" font-size="17" font-weight="800" fill="%s" stroke="white" stroke-width="4" paint-order="stroke" text-anchor="middle" dominant-baseline="middle">%s</text>'%(p[0],p[1],col,t))
            elif o[0]=='badge':
                out.append('<g><rect x="%.0f" y="%.0f" width="58" height="20" rx="10" fill="#e8aa3c"/><text x="%.0f" y="%.0f" font-size="11" font-weight="700" fill="#1d2228" text-anchor="middle" dominant-baseline="middle">%s</text></g>'%(x0+6,y0+6,x0+35,y0+16.5,o[1]))
        out.append('</svg>'); return ''.join(out)


def prism_x(s,prof,x0,x1,col):
    """Profil [(y,z)...] gegen den Uhrzeigersinn, entlang X extrudiert."""
    n=len(prof)
    A=[(x0,y,z) for y,z in prof]; B=[(x1,y,z) for y,z in prof]
    for i in range(n):
        j=(i+1)%n; dy=prof[j][0]-prof[i][0]; dz=prof[j][1]-prof[i][1]
        nn=norm((0,dz,-dy))
        s.face([A[i],A[j],B[j],B[i]],col,nn)
    s.face(B,col,(1,0,0)); s.face(list(reversed(A)),col,(-1,0,0))

class Xf:
    """Zeichnet in lokalen Koordinaten, Rotation M (Zeilen) + Versatz o."""
    def __init__(s,sc,M,o): s.s=sc; s.M=M; s.o=o
    def v(s,p): return tuple(dot(r,p) for r in s.M)
    def p(s,p): return add(s.v(p),s.o)
    def box(s,lo,hi,col):
        c=mul(add(lo,hi),0.5); h=mul(sub(hi,lo),0.5)
        s.s.box(s.p(c),h,col,ax=(s.v((1,0,0)),s.v((0,1,0)),s.v((0,0,1))))
    def obox(s,c,h,col,ax): s.s.box(s.p(c),h,col,ax=tuple(s.v(a) for a in ax))
    def cyl(s,a,b,r,col,n=36): s.s.cyl(s.p(a),s.p(b),r,col,n=n)
    def tool(s,tip,up): s.s.tool(s.p(tip),s.v(up))
    def arc(s,c,ax,r,t0,t1,L,e1): s.s.arc(s.p(c),s.v(ax),r,t0,t1,L,e1=s.v(e1))
    def axisline(s,c,ax,l,L): s.s.axisline(s.p(c),s.v(ax),l,L)

ID=((1,0,0),(0,1,0),(0,0,1))

# ---------- Baugruppen ----------
def bed(s,w=220,d=150,h=16):
    s.boxr((-w/2,-d/2,-h),(w/2,d/2,0),COL['table'])
    for y in (-45,-15,15,45):
        s.face([(-w/2+4,y-3,0.3),(w/2-4,y-3,0.3),(w/2-4,y+3,0.3),(-w/2+4,y+3,0.3)],(30,33,37),(0,0,1))

def rtable(s,c,r=85,h=16,turn=False):
    s.cyl((c[0],c[1],c[2]-h),c,r,COL['table'],n=48,capcol=(64,71,79))
    if turn:
        s.cyl(c,(c[0],c[1],c[2]+14),r*0.42,COL['rot'],n=32)
        s.cyl((c[0],c[1],c[2]+14),(c[0],c[1],c[2]+58),r*0.2,COL['work'],n=28)

def spindle_simple(s,tip,top=200,w=34):
    s.tool(tip)
    z1=tip[2]+39
    s.cyl((tip[0],tip[1],z1),(tip[0],tip[1],z1+38),17,COL['head'],n=32)
    s.boxr((tip[0]-w,tip[1]-w,z1+38),(tip[0]+w,tip[1]+w,top),COL['head'])

def fork_head(s,tip,axis,letter,arm_side='both',cstage=False,arc_on=True,col_top=COL['body']):
    """Schwenkkopf mit Drehachse axis ('x' oder 'y') durch Spindelgehäuse."""
    x,y,z=tip
    s.tool(tip)
    zp=z+95  # Schwenkpunkt
    s.cyl((x,y,z+39),(x,y,z+70),16,COL['head'],n=32)
    s.boxr((x-20,y-20,z+70),(x+20,y+20,zp+18),COL['head'])
    sides=[-1,1] if arm_side=='both' else [arm_side]
    for sg in sides:
        if axis=='x':
            s.boxr((x+sg*22-(6 if sg>0 else 6),y-18,zp-16),(x+sg*22+(6 if sg>0 else 6),y+18,zp+48),COL['head'])
            s.cyl((x+sg*16,y,zp),(x+sg*30,y,zp),15,COL['rot'],n=28)
        else:
            s.boxr((x-18,y+sg*22-6,zp-16),(x+18,y+sg*22+6,zp+48),COL['head'])
            s.cyl((x,y+sg*16,zp),(x,y+sg*30,zp),15,COL['rot'],n=28)
    ztop=zp+48
    if cstage:
        s.cyl((x,y,ztop),(x,y,ztop+30),40,COL['rot'],n=40)
        s.boxr((x-44,y-44,ztop+30),(x+44,y+44,ztop+80),col_top)
        s.axisline((x,y,ztop+15),(0,0,1),75,'C')
        s.arc((x,y,ztop+15),(0,0,1),58,200,335,'C',e1=(1,0,0))
    else:
        s.boxr((x-44,y-40,ztop),(x+44,y+40,ztop+45),col_top)
    if axis=='x':
        s.axisline((x,y,zp),(1,0,0),70,'A')
        if arc_on: s.arc((x+48,y,zp),(1,0,0),36,-75,75,'A',e1=(0,-1,0))
    else:
        s.axisline((x,y,zp),(0,1,0),70,'B')
        if arc_on: s.arc((x,y,zp),(0,1,0),82,-38,38,'B',e1=(0,0,-1))

def side_head(s,tip,axis,cstage=True):
    """Einseitiger Schwenkkopf (Spindel seitlich am Drehgelenk)."""
    x,y,z=tip
    s.tool(tip)
    zp=z+100
    s.cyl((x,y,z+39),(x,y,z+70),16,COL['head'],n=32)
    s.boxr((x-22,y-22,z+70),(x+22,y+22,zp+22),COL['head'])
    if axis=='x':
        s.cyl((x-22,y,zp),(x-40,y,zp),26,COL['rot'],n=32)
        arm=((x-66,y-30,zp-30),(x-40,y+30,zp+70)); pc=(x-53,y,zp+70)
        let='A'; av=(1,0,0)
    else:
        s.cyl((x,y+22,zp),(x,y+40,zp),26,COL['rot'],n=32)
        arm=((x-30,y+40,zp-30),(x+30,y+66,zp+70)); pc=(x,y+53,zp+70)
        let='B'; av=(0,1,0)
    s.boxr(arm[0],arm[1],COL['head'])
    cx,cy=pc[0],pc[1]; zt=zp+70
    if cstage:
        s.cyl((cx,cy,zt),(cx,cy,zt+28),38,COL['rot'],n=40)
        s.boxr((cx-42,cy-42,zt+28),(cx+42,cy+42,zt+75),COL['body'])
        s.axisline((cx,cy,zt+14),(0,0,1),70,'C')
        s.arc((cx,cy,zt+14),(0,0,1),56,200,335,'C',e1=(1,0,0))
    else:
        s.boxr((cx-42,cy-42,zt),(cx+42,cy+42,zt+45),COL['body'])
    s.axisline((x,y,zp),av,80,let)
    if axis=='x': s.arc((x+30,y,zp),(1,0,0),40,-80,80,let,e1=(0,-1,0))
    else: s.arc((x,y-30,zp),(0,1,0),70,-40,40,let,e1=(0,0,-1))

def nut_head(s,tip,cstage=False):
    """Nutierender 45°-Kopf: Drehachse um 45° in XZ geneigt."""
    x,y,z=tip
    s.tool(tip)
    s.cyl((x,y,z+39),(x,y,z+72),16,COL['head'],n=32)
    s.boxr((x-26,y-26,z+72),(x+26,y+26,z+118),COL['head'])
    n=norm((-1,0,1)); jc=(x-14,y,z+132)
    s.cyl(sub(jc,mul(n,6)),add(jc,mul(n,6)),38,COL['rot'],n=40)
    # schräger Oberteil
    u=norm((1,0,1));
    s.box(add(jc,mul(n,40)),(34,30,34),COL['body'],ax=(u,(0,1,0),n))
    s.axisline(jc,n,95,'B')
    s.arc(add(jc,mul(n,-4)),n,62,170,330,'B',e1=(0,-1,0))
    top=add(jc,mul(n,74))
    if cstage:
        s.cyl(top,add(top,(0,0,26)),36,COL['rot'],n=40)
        s.boxr((top[0]-40,y-40,top[2]+26),(top[0]+40,y+40,top[2]+70),COL['body'])
        s.axisline((top[0],y,top[2]+13),(0,0,1),60,'C')
        s.arc((top[0],y,top[2]+13),(0,0,1),54,200,335,'C',e1=(1,0,0))
    return top


def plate_head(s,tip):
    """Schwenkkopf B an einer Platte am Z-Schlitten (Drehachse senkrecht zur Platte, entlang Y)."""
    x,y,z=tip
    s.tool(tip)
    zp=z+100
    s.boxr((x-60,y+44,zp-50),(x+60,y+64,zp+150),COL['body'])      # Z-Platte
    s.boxr((x-70,y+64,zp-10),(x+70,y+90,zp+170),COL['plate'])     # Z-Schlitten
    s.cyl((x,y+44,zp),(x,y+26,zp),36,COL['rot'],n=40)              # Drehlager B
    s.cyl((x,y,z+39),(x,y,z+70),16,COL['head'],n=32)
    s.box((x,y-2,zp-6),(26,28,36),COL['head'])
    s.axisline((x,y,zp),(0,1,0),95,'B')
    s.arc((x,y-36,zp),(0,1,0),80,-42,42,'B',e1=(0,0,-1))

def trunnion_AC(s,turn=False):
    s.boxr((-150,-85,-20),(150,85,0),COL['body'])
    for sg in (-1,1):
        s.boxr((sg*118-14,-40,0),(sg*118+14,40,100),COL['plate'])
        s.cyl((sg*104,0,80),(sg*132,0,80),22,COL['rot'],n=28)
    s.boxr((-104,-55,22),(104,55,40),COL['head'])
    for sg in (-1,1): s.boxr((sg*100-6,-45,22),(sg*100+6,45,88),COL['head'])
    rtable(s,(0,0,58),r=62,h=18,turn=turn)
    s.axisline((0,0,80),(1,0,0),175,'A')
    s.arc((156,0,80),(1,0,0),34,-80,80,'A',e1=(0,-1,0))
    s.axisline((0,0,58),(0,0,1),110,'C')
    s.arc((0,0,64),(0,0,1),80,205,330,'C',e1=(1,0,0))
    return (0,0,58+(58 if turn else 0))

def nut_table(s,turn=False):
    s.boxr((-125,-110,-20),(125,125,0),COL['body'])
    # fester Bock mit 45°-Fläche (Linie z = y + 51)
    prism_x(s,[(-51,0),(120,0),(120,160),(109,160)],-88,88,COL['plate'])
    # Schwenkteil: Rückseite auf der 45°-Fläche, Oberseite waagerecht
    prism_x(s,[(-95,8),(-47,8),(40,95),(-95,95)],-84,84,COL['head'])
    rtable(s,(0,-28,113),r=70,h=18,turn=turn)
    n=norm((0,-1,1)); jc=(0,-2,52)
    s.axisline(jc,n,130,'B')
    s.arc(add(jc,mul(n,-30)),n,95,200,340,'B',e1=(1,0,0))
    s.axisline((0,-28,113),(0,0,1),105,'C')
    s.arc((0,-28,119),(0,0,1),86,205,330,'C',e1=(1,0,0))
    return (0,-28,113+(58 if turn else 0))

def cradle_wall(s,tilt='B',rot='C',turn=False):
    s.boxr((-140,95,-20),(140,120,190),COL['plate'])
    s.cyl((0,95,80),(0,70,80),40,COL['rot'],n=36)
    s.boxr((-80,-70,20),(80,70,60),COL['head'])
    s.boxr((-30,55,30),(30,70,100),COL['head'])
    rtable(s,(0,0,78),r=74,h=18,turn=turn)
    s.axisline((0,0,80),(0,1,0),150,tilt)
    s.arc((0,-90,80),(0,1,0),100,-42,42,tilt,e1=(0,0,-1))
    s.axisline((0,0,78),(0,0,1),110,rot)
    s.arc((0,0,84),(0,0,1),90,205,330,rot,e1=(1,0,0))
    return (0,0,78+(58 if turn else 0))

def vdisk(s,turn=False,x=-70):
    s.boxr((x-60,-55,0),(x-22,55,40),COL['plate'])
    s.boxr((x-60,-40,40),(x-22,40,150),COL['plate'])
    s.cyl((x-22,0,95),(x,0,95),80,COL['table'],n=48,capcol=(64,71,79))
    s.cyl((x,0,95),(x+70,0,95),22,COL['work'],n=28)
    s.axisline((x,0,95),(1,0,0),150,'A')
    s.arc((x-10,0,95),(1,0,0),98,-70,55,'A',e1=(0,-1,0))

def head_plain(s,tip):
    spindle_simple(s,tip)

# ---------- Szenen ----------
S_ = {}
def scene(key):
    def deco(f):
        s=Scene(); f(s); S_[key] = s; return f
    return deco

T=(('X',(1,0,0)),('Y',(0,1,0)),('Z',(0,0,1)))

@scene('F4-K-A')
def _(s): bed(s); fork_head(s,(0,0,30),'x','A'); s.triad((60,-40,0))
@scene('F4-K-B')
def _(s): bed(s); plate_head(s,(0,-10,30)); s.triad((60,-40,0))
@scene('F4-T-C')
def _(s):
    rtable(s,(0,0,0),r=95,h=22); s.axisline((0,0,0),(0,0,1),120,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    spindle_simple(s,(40,10,30)); s.triad((70,-50,2))
@scene('F4-T-A')
def _(s):
    bed(s,w=260); vdisk(s)
    spindle_simple(s,(-25,0,125),top=300); s.triad((70,-50,0))

def lathe(s,y=True):
    s.boxr((-230,-60,0),(-150,60,180),COL['plate'])
    s.cyl((-150,0,95),(-128,0,95),72,COL['table'],n=48,capcol=(64,71,79))
    s.cyl((-128,0,95),(-100,0,95),55,COL['rot'],n=40)
    s.cyl((-100,0,95),(-25,0,95),22,COL['work'],n=28)
    # Revolver
    s.boxr((10,-40,160),(110,40,250),COL['body'])
    s.cyl((10,0,205),(-20,0,205),62,COL['head'],n=8)
    s.boxr((-62,-12,128),(-38,12,150),COL['holder'])
    s.cyl((-50,0,128),(-50,0,120),4,COL['tool'],n=12)
    s.axisline((-100,0,95),(1,0,0),170,'C')
    s.arc((-139,0,95),(1,0,0),92,-75,60,'C',e1=(0,-1,0))
    ax=[('Z',(1,0,0)),('X',(0,0,1))]+([('Y',(0,1,0))] if y else [])
    s.triad((40,-70,40),ax=tuple(ax))
@scene('D4-R-XYZC')
def _(s): lathe(s,True)
@scene('D4-R-XZC')
def _(s): lathe(s,False)

@scene('F5-KK-CA-G')
def _(s): bed(s); fork_head(s,(0,0,30),'x','A',cstage=True); s.triad((60,-40,0))
@scene('F5-KK-CB-G')
def _(s): bed(s); fork_head(s,(0,0,30),'y','B',cstage=True); s.triad((60,-40,0))
@scene('F5-KK-CB-E')
def _(s): bed(s); side_head(s,(0,-10,30),'y'); s.triad((60,-40,0))
@scene('F5-KK-CA-E')
def _(s): bed(s); side_head(s,(20,0,30),'x'); s.triad((60,-40,0))

@scene('F5-KT-AC')
def _(s):
    rtable(s,(0,0,0),r=95,h=22); s.axisline((0,0,0),(0,0,1),100,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    side_head(s,(20,0,30),'x',cstage=False); s.triad((75,-50,2))
@scene('F5-KT-B45C')
def _(s):
    rtable(s,(0,0,0),r=95,h=22); s.axisline((0,0,0),(0,0,1),100,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    top=nut_head(s,(10,0,30))
    s.boxr((top[0]-30,-30,top[2]-6),(top[0]+30,30,top[2]+60),COL['body'])
    s.triad((75,-50,2))
@scene('F5-KT-BC')
def _(s):
    rtable(s,(0,0,0),r=95,h=22); s.axisline((0,0,0),(0,0,1),100,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    fork_head(s,(10,0,30),'y','B'); s.triad((75,-50,2))
@scene('F5-KT-BA')
def _(s):
    bed(s,w=280); vdisk(s,x=-80)
    fork_head(s,(-25,0,125),'y','B'); s.triad((90,-55,0))

@scene('F5-TT-AC')
def _(s): o=trunnion_AC(s); spindle_simple(s,(20,0,120),top=290); s.triad((170,-80,-20))
@scene('F5-TT-B45C')
def _(s): nut_table(s); spindle_simple(s,(20,-5,170),top=330); s.triad((150,-90,-20))
@scene('F5-TT-BC')
def _(s): cradle_wall(s); spindle_simple(s,(15,0,140),top=300); s.triad((150,-70,-20))

def horiz_spindle(s,tip):
    x,y,z=tip
    s.cyl((x,y,z),(x+26,y,z),3.2,COL['tool'],n=16)
    s.cyl((x+26,y,z),(x+39,y,z),8,COL['holder'],n=24)
    s.cyl((x+39,y,z),(x+75,y,z),17,COL['head'],n=32)
    s.boxr((x+75,y-36,z-36),(x+170,y+36,z+36),COL['head'])
@scene('F5-TT-AB-H')
def _(s):
    cradle_wall(s,tilt='A',rot='B')
    s.cyl((0,0,96),(0,0,150),26,COL['work'],n=28)
    horiz_spindle(s,(30,0,128))
    s.triad((150,-70,-20),ax=(('X',(0,1,0)),('Y',(0,0,1)),('Z',(1,0,0))))

# Fräs-Drehen
@scene('FD5-KT-B45C')
def _(s):
    rtable(s,(0,0,0),r=95,h=22,turn=True); s.axisline((0,0,0),(0,0,1),120,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    top=nut_head(s,(45,0,62))
    s.boxr((top[0]-30,-30,top[2]-6),(top[0]+30,30,top[2]+60),COL['body'])
    s.badge('Drehen'); s.triad((80,-55,2))
@scene('FD5-KT-BC-L')
def _(s):
    s.boxr((-230,-60,0),(-150,60,180),COL['plate'])
    s.cyl((-150,0,95),(-128,0,95),72,COL['table'],n=48,capcol=(64,71,79))
    s.cyl((-128,0,95),(-100,0,95),55,COL['rot'],n=40)
    s.cyl((-100,0,95),(-20,0,95),24,COL['work'],n=28)
    s.axisline((-100,0,95),(1,0,0),170,'C')
    s.arc((-139,0,95),(1,0,0),92,-75,60,'C',e1=(0,-1,0))
    fork_head(s,(-55,0,124),'y','B')
    s.badge('Drehen')
    s.triad((40,-70,40),ax=(('Z',(1,0,0)),('X',(0,0,1)),('Y',(0,1,0))))
@scene('FD5-KT-AC')
def _(s):
    rtable(s,(0,0,0),r=95,h=22,turn=True); s.axisline((0,0,0),(0,0,1),120,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    side_head(s,(42,0,64),'x',cstage=False); s.badge('Drehen'); s.triad((80,-55,2))
@scene('FD5-KT-BC')
def _(s):
    rtable(s,(0,0,0),r=95,h=22,turn=True); s.axisline((0,0,0),(0,0,1),120,'C')
    s.arc((0,0,6),(0,0,1),108,200,330,'C',e1=(1,0,0))
    fork_head(s,(45,0,64),'y','B'); s.badge('Drehen'); s.triad((80,-55,2))
@scene('FD5-TT-AC')
def _(s): trunnion_AC(s,turn=True); spindle_simple(s,(40,0,170),top=330); s.badge('Drehen'); s.triad((170,-80,-20))
@scene('FD5-TT-B45C')
def _(s): nut_table(s,turn=True); spindle_simple(s,(36,-5,215),top=370); s.badge('Drehen'); s.triad((150,-90,-20))
@scene('FD5-TT-BC')
def _(s): cradle_wall(s,turn=True); spindle_simple(s,(36,0,190),top=350); s.badge('Drehen'); s.triad((150,-70,-20))
@scene('FD5-TT-AB-H')
def _(s):
    cradle_wall(s,tilt='A',rot='B',turn=True)
    horiz_spindle(s,(32,0,118)); s.badge('Drehen')
    s.triad((150,-70,-20),ax=(('X',(0,1,0)),('Y',(0,0,1)),('Z',(1,0,0))))

# 6-Achs: zwei Kopf-Drehachsen + Tisch-Drehachse
def table6(s,letter='C'):
    rtable(s,(0,0,0),r=95,h=22); s.axisline((0,0,0),(0,0,1),100,letter)
    s.arc((0,0,6),(0,0,1),108,200,330,letter,e1=(1,0,0))

def nut2_local(t):
    """Doppel-Nutation lokal: Spindel zeigt -z, Ram +z. B45 an Z, C45 an B."""
    t.tool((0,0,0),(0,0,1))
    t.cyl((0,0,39),(0,0,70),16,COL['head'])
    t.box((-24,-24,70),(24,24,116),COL['head'])
    n2=norm((0,-1,1)); J2=(0,0,124)
    t.cyl(sub(J2,mul(n2,7)),add(J2,mul(n2,7)),30,COL['rot'],n=40)
    n1=norm((-1,0,1)); J1=add(J2,mul(n1,64))
    t.obox(mul(add(J1,J2),0.5),(22,24,30),COL['head'],(norm((1,0,1)),(0,1,0),n1))
    t.cyl(sub(J1,mul(n1,7)),add(J1,mul(n1,7)),34,COL['rot'],n=40)
    t.box((J1[0]-40,-40,J1[2]+14),(J1[0]+40,40,J1[2]+100),COL['body'])
    t.axisline(J1,n1,90,'B'); t.arc(J1,n1,56,160,320,'B',(0,-1,0))
    t.axisline(J2,n2,80,'C'); t.arc(J2,n2,46,200,340,'C',(1,0,0))

def orth_local(t):
    """B/C 90° lokal: Spindel zeigt -z, B um Ram-Achse (z), C quer (x)."""
    t.tool((0,0,0),(0,0,1))
    t.cyl((0,0,39),(0,0,70),16,COL['head'])
    t.box((-24,-24,70),(24,24,120),COL['head'])
    t.cyl((-24,0,95),(-38,0,95),20,COL['rot'])
    t.box((-52,-26,80),(-38,26,150),COL['head'])
    t.box((-52,-26,150),(30,26,163),COL['head'])
    t.cyl((-11,0,163),(-11,0,177),32,COL['rot'],n=40)
    t.box((-47,-36,177),(25,36,265),COL['body'])
    t.axisline((-11,0,170),(0,0,1),105,'B'); t.arc((-11,0,170),(0,0,1),50,200,335,'B',(1,0,0))
    t.axisline((-30,0,95),(1,0,0),70,'C'); t.arc((-62,0,95),(1,0,0),30,-80,80,'C',(0,-1,0))

ZH_Y=((1,0,0),(0,0,1),(0,-1,0))   # lokal +z -> Welt +Y (Ram nach hinten), Spindel nach vorn
ZH_X=((0,0,1),(0,1,0),(-1,0,0))   # lokal +z -> Welt +X (Ram nach rechts), Spindel nach links

@scene('F6-KKT-BC45-C')
def _(s):
    table6(s)
    tip=(0,-10,70); x,y,z=tip
    s.boxr((x-60,y+66,150),(x+60,y+86,345),COL['body'])
    s.boxr((x-70,y+86,190),(x+70,y+112,365),COL['plate'])
    H=(x,y+66,262); n=norm((0,-1,-1))
    s.cyl(H,add(H,(0,-18,0)),34,COL['rot'],n=40)
    J=(x,y,z+126)
    s.box(mul(add(add(H,(0,-18,0)),J),0.5),(22,22,38),COL['head'],ax=((1,0,0),norm((0,1,-1)),mul(n,-1)))
    s.cyl(add(J,mul(n,-7)),add(J,mul(n,7)),30,COL['rot'],n=40)
    s.boxr((x-24,y-24,z+70),(x+24,y+24,z+118),COL['head'])
    s.cyl((x,y,z+39),(x,y,z+70),16,COL['head'],n=32); s.tool(tip)
    s.axisline(H,(0,1,0),100,'B'); s.arc((x,y-45,262),(0,1,0),60,-50,50,'B',e1=(0,0,1))
    s.axisline(J,n,70,'C'); s.arc(J,n,46,200,340,'C',e1=(1,0,0))
    s.triad((75,-50,2))

@scene('F6-KKT-B45C45-C')
def _(s): table6(s); nut2_local(Xf(s,ID,(25,0,70))); s.triad((75,-50,2))
@scene('F6-KKT-B45C45-C-ZH')
def _(s): table6(s); nut2_local(Xf(s,ZH_Y,(0,-60,110))); s.triad((75,-50,2))
@scene('F6-KKT-BC-C-ZH')
def _(s): table6(s); orth_local(Xf(s,ZH_X,(-20,0,100))); s.triad((75,-50,2))
@scene('F6-KKT-BC-C-H')
def _(s):
    table6(s)
    T=(-40,-10,95); x,y,z=T
    s.tool(T,(1,0,0))
    s.cyl((x+39,y,z),(x+70,y,z),16,COL['head'],n=32)
    s.boxr((x+70,y-24,z-24),(x+116,y+24,z+24),COL['head'])          # Spindelgehaeuse
    s.cyl((x+93,y,z+24),(x+93,y,z+38),28,COL['rot'],n=40)           # C-Lager
    s.boxr((x+65,y-28,z+38),(x+121,y+28,z+95),COL['head'])          # Zwischenteil
    s.cyl((x+93,y+28,z+70),(x+93,y+46,z+70),34,COL['rot'],n=40)     # B-Lager
    s.boxr((x+33,y+46,z+5),(x+153,y+66,z+205),COL['body'])          # Z-Platte
    s.boxr((x+23,y+66,z+25),(x+163,y+92,z+225),COL['plate'])        # Z-Schlitten
    s.axisline((x+93,y,z+70),(0,1,0),95,'B'); s.arc((x+93,y-40,z+70),(0,1,0),62,-50,50,'B',e1=(0,0,1))
    s.axisline((x+93,y,z+31),(0,0,1),80,'C'); s.arc((x+93,y,z+31),(0,0,1),46,200,335,'C',e1=(1,0,0))
    s.triad((75,-50,2))
@scene('F6-KKT-CA-C')
def _(s): table6(s); fork_head(s,(10,0,30),'x','A',cstage=True); s.triad((75,-50,2))


# ------------------------------------------------------------------ Texte
# (Kurzname, Aufbau DE, Aufbau EN, Drehachsen DE, Drehachsen EN)
GROUPS = [
    ("4-Achs-Fräsen", "4-axis mills", "3 Linear- + 1 Drehachse", "3 linear + 1 rotary axis", [
        ("F4-K-A", "Schwenkkopf A", "Swivel head A", "Kopf: A", "Head: A"),
        ("F4-K-B", "Schwenkkopf B an Z-Platte (Mikron)", "Swivel head B on Z plate (Mikron)",
         "Kopf: B, Drehachse senkrecht zur Z-Platte", "Head: B, axis normal to the Z plate"),
        ("F4-T-C", "Rundtisch C", "Rotary table C", "Tisch: C", "Table: C"),
        ("F4-T-A", "Teilapparat A (liegend)", "Indexer A (horizontal)", "Tisch: A", "Table: A"),
    ]),
    ("4-Achs-Drehen", "4-axis lathes", "Revolver-Drehmaschine mit C-Achse", "Turret lathe with C axis", [
        ("D4-R-XYZC", "Revolver XYZ + C", "Turret XYZ + C", "Spindel: C", "Spindle: C"),
        ("D4-R-XZC", "Revolver XZ + C", "Turret XZ + C", "Spindel: C", "Spindle: C"),
    ]),
    ("5-Achs-Fräsen – Kopf/Kopf", "5-axis mills – head/head", "Beide Drehachsen im Kopf",
     "Both rotary axes in the head", [
        ("F5-KK-CA-G", "Gabelkopf C/A", "Fork head C/A", "Kopf: C → A", "Head: C → A"),
        ("F5-KK-CB-G", "Gabelkopf C/B", "Fork head C/B", "Kopf: C → B", "Head: C → B"),
        ("F5-KK-CB-E", "Einseitiger Schwenkkopf C/B", "Single-sided swivel head C/B", "Kopf: C → B (versetzt)",
         "Head: C → B (offset)"),
        ("F5-KK-CA-E", "Einseitiger Schwenkkopf C/A", "Single-sided swivel head C/A", "Kopf: C → A (versetzt)",
         "Head: C → A (offset)"),
    ]),
    ("5-Achs-Fräsen – Kopf/Tisch", "5-axis mills – head/table", "Eine Drehachse im Kopf, eine im Tisch",
     "One rotary axis in the head, one in the table", [
        ("F5-KT-AC", "Schwenkkopf A + Rundtisch C", "Swivel head A + rotary table C", "Kopf: A · Tisch: C",
         "Head: A · table: C"),
        ("F5-KT-B45C", "Nutationskopf 45° + Rundtisch C", "Nutating head 45° + rotary table C",
         "Kopf: B45 · Tisch: C", "Head: B45 · table: C"),
        ("F5-KT-BC", "Schwenkkopf B + Rundtisch C", "Swivel head B + rotary table C", "Kopf: B · Tisch: C",
         "Head: B · table: C"),
        ("F5-KT-BA", "Schwenkkopf B + Teilapparat A", "Swivel head B + indexer A", "Kopf: B · Tisch: A",
         "Head: B · table: A"),
    ]),
    ("5-Achs-Fräsen – Tisch/Tisch", "5-axis mills – table/table", "Beide Drehachsen im Tisch",
     "Both rotary axes in the table", [
        ("F5-TT-AC", "Schwenkbrücke A/C", "Trunnion A/C", "Tisch: A → C", "Table: A → C"),
        ("F5-TT-B45C", "Nutationstisch 45° + C", "Nutating table 45° + C", "Tisch: B45 → C", "Table: B45 → C"),
        ("F5-TT-BC", "Schwenkwiege B/C (wandseitig)", "Swivel cradle B/C (wall mounted)", "Tisch: B → C",
         "Table: B → C"),
        ("F5-TT-AB-H", "Horizontal: Schwenk A + Rundtisch B", "Horizontal: tilt A + rotary table B",
         "Tisch: A → B, Spindel liegend", "Table: A → B, horizontal spindle"),
    ]),
    ("5-Achs-Fräs-Drehen", "5-axis mill-turn", "Wie Fräsen, die Drehachse dient zusätzlich als Drehspindel",
     "As milling, the rotary axis also works as turning spindle", [
        ("FD5-KT-B45C", "Nutationskopf 45° + Drehtisch C", "Nutating head 45° + turning table C",
         "Kopf: B45 · Tisch: C (Drehen)", "Head: B45 · table: C (turning)"),
        ("FD5-KT-BC-L", "B-Kopf + liegende Drehspindel C", "B head + horizontal turning spindle C",
         "Kopf: B · Spindel: C", "Head: B · spindle: C"),
        ("FD5-KT-AC", "Einseitiger A-Kopf + Drehtisch C", "Single-sided A head + turning table C",
         "Kopf: A · Tisch: C (Drehen)", "Head: A · table: C (turning)"),
        ("FD5-KT-BC", "B-Kopf + Drehtisch C", "B head + turning table C", "Kopf: B · Tisch: C (Drehen)",
         "Head: B · table: C (turning)"),
        ("FD5-TT-AC", "Schwenkbrücke A/C mit Drehen", "Trunnion A/C with turning", "Tisch: A → C (Drehen)",
         "Table: A → C (turning)"),
        ("FD5-TT-B45C", "Nutationstisch 45° + C mit Drehen", "Nutating table 45° + C with turning",
         "Tisch: B45 → C (Drehen)", "Table: B45 → C (turning)"),
        ("FD5-TT-BC", "Schwenkwiege B/C mit Drehen", "Swivel cradle B/C with turning", "Tisch: B → C (Drehen)",
         "Table: B → C (turning)"),
        ("FD5-TT-AB-H", "Horizontal A/B mit Drehen", "Horizontal A/B with turning", "Tisch: A → B (Drehen)",
         "Table: A → B (turning)"),
    ]),
    ("6-Achs-Fräsen", "6-axis mills", "Zwei Drehachsen im Kopf + Rundtisch (redundant)",
     "Two rotary axes in the head + rotary table (redundant)", [
        ("F6-KKT-BC45-C", "Platten-Schwenkkopf B + C 45° · Tisch C", "Plate swivel head B + C 45° · table C",
         "Kopf: B (Platte an Z) → C45 · Tisch: C", "Head: B (Z plate) → C45 · table: C"),
        ("F6-KKT-B45C45-C", "Doppel-Nutationskopf B45/C45 · Tisch C", "Double nutating head B45/C45 · table C",
         "Kopf: B45 an Z → C45 an B · Tisch: C", "Head: B45 on Z → C45 on B · table: C"),
        ("F6-KKT-B45C45-C-ZH", "Doppel-Nutationskopf, Z waagerecht · Tisch C",
         "Double nutating head, horizontal Z · table C", "Kopf: B45 → C45, Spindel nach vorn · Tisch: C",
         "Head: B45 → C45, spindle to the front · table: C"),
        ("F6-KKT-BC-C-ZH", "Kopf B/C 90°, Z waagerecht · Tisch C", "Head B/C 90°, horizontal Z · table C",
         "Kopf: B → C (90°), Spindel waagerecht · Tisch: C", "Head: B → C (90°), horizontal spindle · table: C"),
        ("F6-KKT-BC-C-H", "Platten-Schwenkkopf B + C 90°, Spindel waagerecht · Tisch C",
         "Plate swivel head B + C 90°, horizontal spindle · table C",
         "Kopf: B (Platte an Z) → C (90°), Spindel waagerecht · Tisch: C",
         "Head: B (Z plate) → C (90°), horizontal spindle · table: C"),
        ("F6-KKT-CA-C", "Gabelkopf C/A · Tisch C", "Fork head C/A · table C", "Kopf: C → A · Tisch: C",
         "Head: C → A · table: C"),
    ]),
]

T = {
    "de": dict(
        title="LCNC-Cyclo<br/>Kinematik-Katalog",
        intro="Alle {n} Maschinenkinematiken mit Kurzname, Aufbau und LinuxCNC-Kinematik der passenden "
              "Simulationsmaschine. Die Bilder sind schematisch und zeigen nur, welche Achse sich wo dreht – "
              "keine echte Maschine eines Herstellers. Stand: {date}.",
        legend="Namensschema",
        scheme="<b>Kurzname</b> = Klasse + Achszahl – Aufbau – Drehachsen [– Zusatz], z. B. "
               "<font name='DVM' size='8.4'>F5-TT-BC</font>",
        keys=[("F / D / FD", "Fräsen / Drehen / Fräs-Drehen"), ("4 / 5 / 6", "Anzahl gesteuerter Achsen"),
              ("K / T", "Drehachse im Kopf / im Tisch, Reihenfolge von Z nach unten"),
              ("G / E", "Gabelkopf / einseitiger Kopf"), ("B45 / C45", "nutierende Achse, 45° geneigt"),
              ("H / L / R", "Spindel liegend / Drehspindel liegend / Revolver"),
              ("ZH", "Z-Achse und Spindel waagerecht")],
        colors="Farben: <font color='#d6453d'><b>A</b></font> dreht um X, <font color='#2f9e57'><b>B</b></font> "
               "um Y, <font color='#2f6fd6'><b>C</b></font> um Z; gestrichelt = Drehachse. Kleine Pfeile = "
               "Koordinatensystem am Werkstück.",
        six="Bei 6 Achsen heißen Kopf und Tisch im Kurznamen beide C. In LinuxCNC gibt es jeden Achsbuchstaben "
            "(XYZ ABC UVW) nur einmal, deshalb laufen die Simulationsmaschinen dort mit XYZABC; in der Oberfläche "
            "kann die Achse trotzdem z. B. als C2 angezeigt werden.",
        kins="LinuxCNC", axes="Achsen", cmd="Start", none="keine Simulationsmaschine",
        own="eigene Maschine: cyclo-MikronSIM (xyzbh-kins)", badge="Drehen",
        footer="LCNC-Cyclo – Kinematik-Katalog · Stand {date}", page="Seite"),
    "en": dict(
        title="LCNC-Cyclo<br/>kinematics catalogue",
        intro="All {n} machine kinematics with short name, layout and the LinuxCNC kinematics of the matching "
              "simulation machine. The pictures are schematic and only show which axis turns where – they are "
              "not real machines of any manufacturer. As of: {date}.",
        legend="Naming scheme",
        scheme="<b>Short name</b> = class + number of axes – layout – rotary axes [– suffix], e.g. "
               "<font name='DVM' size='8.4'>F5-TT-BC</font>",
        keys=[("F / D / FD", "milling / turning / mill-turn"), ("4 / 5 / 6", "number of controlled axes"),
              ("K / T", "rotary axis in the head (Kopf) / table (Tisch), listed from Z downwards"),
              ("G / E", "fork head (Gabel) / single-sided head (einseitig)"),
              ("B45 / C45", "nutating axis, tilted 45°"),
              ("H / L / R", "horizontal spindle / horizontal turning spindle / turret (Revolver)"),
              ("ZH", "Z axis and spindle horizontal")],
        colors="Colours: <font color='#d6453d'><b>A</b></font> turns about X, <font color='#2f9e57'><b>B</b></font> "
               "about Y, <font color='#2f6fd6'><b>C</b></font> about Z; dashed = rotary axis. Small arrows = "
               "work coordinate system.",
        six="With 6 axes, head and table are both called C in the short name. LinuxCNC has each axis letter "
            "(XYZ ABC UVW) only once, so the simulation machines use XYZABC; the user interface can still show "
            "the axis e.g. as C2.",
        kins="LinuxCNC", axes="Axes", cmd="Start", none="no simulation machine",
        own="own machine: cyclo-MikronSIM (xyzbh-kins)", badge="Turning",
        footer="LCNC-Cyclo – kinematics catalogue · {date}", page="Page"),
}


def sim_info(key: str):
    """Kinematik und Achsen der Simulationsmaschine cyclo_<key>, falls vorhanden."""
    p = os.path.join(CFG, "cyclo_" + key)
    if not os.path.isdir(p):
        return None
    for f in sorted(os.listdir(p)):
        if f.endswith(".ini") and not f.endswith("_axis.ini"):
            ini = open(os.path.join(p, f), encoding="utf-8").read()
            k = re.search(r"^KINEMATICS\s*=\s*(\S+)", ini, re.M)
            c = re.search(r"^COORDINATES\s*=\s*(.+)$", ini, re.M)
            return (k.group(1) if k else "?", c.group(1).replace(" ", "") if c else "?")
    return None


def build_pdf(lang: str, out: str, date: str):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, KeepTogether, PageBreak, PageTemplate,
                                    Paragraph, Spacer, Table, TableStyle)

    F = "/usr/share/fonts/truetype/dejavu/"
    pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
    pdfmetrics.registerFont(TTFont("DVM", F + "DejaVuSansMono.ttf"))
    registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
    L = T[lang]
    ACC = colors.HexColor("#2f5d8a")
    st = {
        "h0": ParagraphStyle("h0", fontName="DVB", fontSize=24, leading=30, textColor=ACC, spaceAfter=6 * mm),
        "h1": ParagraphStyle("h1", fontName="DVB", fontSize=15, leading=19, textColor=ACC, spaceBefore=2 * mm,
                             spaceAfter=1 * mm),
        "sub": ParagraphStyle("sub", fontName="DV", fontSize=9, leading=12, textColor=colors.HexColor("#555555"),
                              spaceAfter=3 * mm),
        "p": ParagraphStyle("p", fontName="DV", fontSize=9.2, leading=12.6, spaceAfter=1.6 * mm),
        "name": ParagraphStyle("n", fontName="DVB", fontSize=10.5, leading=13),
        "cell": ParagraphStyle("c", fontName="DV", fontSize=8, leading=10.2),
        "small": ParagraphStyle("s", fontName="DV", fontSize=7.4, leading=9.4, textColor=colors.HexColor("#555555")),
        "key": ParagraphStyle("k", fontName="DVM", fontSize=8.4, leading=11),
    }

    def footer(c, doc):
        c.saveState()
        c.setFont("DV", 7.5)
        c.setFillColor(colors.HexColor("#777777"))
        c.drawString(18 * mm, 10 * mm, L["footer"].format(date=date))
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{L['page']} {doc.page}")
        c.restoreState()

    title = "LCNC-Cyclo – " + ("Kinematik-Katalog" if lang == "de" else "kinematics catalogue")
    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                          bottomMargin=17 * mm, title=title, author="LCNC-Cyclo")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width,
                                                             doc.height)], onPage=footer)])
    W = doc.width
    n = sum(len(g[4]) for g in GROUPS)
    S = [Spacer(1, 14 * mm), Paragraph(L["title"], st["h0"]),
         Paragraph(L["intro"].format(n=n, date=date), st["p"]), Spacer(1, 2 * mm)]
    cover = [S_[k].drawing(W / 3 - 4 * mm, 50 * mm, L["badge"]) for k in
             ("F5-TT-AC", "F5-KT-BC", "F4-K-B", "FD5-KT-BC-L", "F5-TT-B45C", "F6-KKT-BC45-C")]
    t = Table([cover[:3], cover[3:]], colWidths=[W / 3] * 3)
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    S += [t, Spacer(1, 4 * mm), Paragraph(L["legend"], st["h1"]), Paragraph(L["scheme"], st["p"])]
    kt = Table([[Paragraph(a, st["key"]), Paragraph(b, st["cell"])] for a, b in L["keys"]],
               colWidths=[28 * mm, W - 28 * mm])
    kt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    S += [kt, Spacer(1, 2 * mm), Paragraph(L["colors"], st["p"]), Paragraph(L["six"], st["p"])]

    CW = W / 2

    def card(key, name, axes):
        info = sim_info(key)
        if key == "F4-K-B":
            kin = L["own"]
        elif info:
            kin = (f"{L['kins']}: <b>{info[0]}</b> · {L['axes']} {info[1]} · {L['cmd']} "
                   f"<font name='DVM' size='7.6'>cyclo-{key}</font>")
        else:
            kin = L["none"]
        box = Table([[S_[key].drawing(CW - 8 * mm, 58 * mm, L["badge"])],
                     [Paragraph(key, st["name"])], [Paragraph(name, st["cell"])],
                     [Paragraph(axes, st["cell"])], [Paragraph(kin, st["small"])]], colWidths=[CW - 4 * mm])
        box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8d0d8")),
                                 ("BACKGROUND", (0, 0), (-1, 0), colors.white),
                                 ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                                 ("BOTTOMPADDING", (0, -1), (-1, -1), 5)]))
        return box

    for i, (gde, gen, sde, sen, items) in enumerate(GROUPS):
        S.append(PageBreak() if i == 0 else CondPageBreak(100 * mm))
        head = [Paragraph(gde if lang == "de" else gen, st["h1"]), Paragraph(sde if lang == "de" else sen, st["sub"])]
        cards = [card(k, nde if lang == "de" else nen, ade if lang == "de" else aen)
                 for k, nde, nen, ade, aen in items]
        rows = [cards[j:j + 2] + ([""] if len(cards[j:j + 2]) == 1 else []) for j in range(0, len(cards), 2)]
        for r, row in enumerate(rows):
            t = Table([row], colWidths=[CW, CW])
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            S.append(KeepTogether(head + [t]) if r == 0 else t)
    doc.build(S)
    print("PDF", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", choices=("de", "en", "all"), default="all")
    ap.add_argument("--out", default=CFG, help="Zielordner (Standard: configs/sim/cyclo)")
    a = ap.parse_args()
    date = datetime.date.today().strftime("%d.%m.%Y")
    for lang in (("de", "en") if a.lang == "all" else (a.lang,)):
        build_pdf(lang, os.path.join(a.out, f"Kinematiken_{'DE' if lang == 'de' else 'ENG'}.pdf"), date)


if __name__ == "__main__":
    main()
