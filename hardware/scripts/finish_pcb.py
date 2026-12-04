import pcbnew
from pcbnew import VECTOR2I,FromMM as M,ToMM
b=pcbnew.LoadBoard('/tmp/stage1.kicad_pcb')
print('ses',pcbnew.ImportSpecctraSES(b,'/tmp/r.ses'))
O=100
gnd=b.FindNet('/GND')
for lay in (pcbnew.F_Cu,pcbnew.B_Cu):
    z=pcbnew.ZONE(b); z.SetLayer(lay); z.SetNet(gnd)
    o=z.Outline(); o.NewOutline()
    for x,y in [(0,0),(29,0),(29,25),(0,25)]: o.Append(M(O+x),M(O+y))
    z.SetLocalClearance(M(0.25)); z.SetMinThickness(M(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(M(0.3)); z.SetThermalReliefSpokeWidth(M(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
# stitching vias
items=[]
for f in b.GetFootprints():
    for p in f.Pads(): items.append((ToMM(p.GetPosition().x)-O,ToMM(p.GetPosition().y)-O,1.0+0.6))
segs=[]
for t in b.GetTracks():
    if t.GetClass()=='PCB_VIA': items.append((ToMM(t.GetPosition().x)-O,ToMM(t.GetPosition().y)-O,0.3+0.3+0.25+0.1))
    else: segs.append((ToMM(t.GetStart().x)-O,ToMM(t.GetStart().y)-O,ToMM(t.GetEnd().x)-O,ToMM(t.GetEnd().y)-O,ToMM(t.GetWidth())/2))
def dseg(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L))
    return ((px-x1-t*dx)**2+(py-y1-t*dy)**2)**.5
n=0
import itertools
xs=[1.0+i*1.6 for i in range(18)]; ys=[1.0+j*1.6 for j in range(14)]
for x in xs:
    for y in ys:
        if x>28.2 or y>24.2: continue
        if 6.6<x<26.9 and y>21.3: continue
        if 3<x<26.5 and 19.6<y<23.4: continue   # ESP antenna keepout
        if any(((x-a)**2+(y-c)**2)**.5<r for a,c,r in items): continue
        if any(dseg(x,y,*s[:4])<s[4]+0.3+0.25 for s in segs): continue
        v=pcbnew.PCB_VIA(b); v.SetPosition(VECTOR2I(M(O+x),M(O+y))); v.SetWidth(M(0.6)); v.SetDrill(M(0.3)); v.SetNet(gnd); b.Add(v)
        items.append((x,y,1.2)); n+=1
print('stitch vias',n)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save('../kicad/rf433-c3.kicad_pcb')
