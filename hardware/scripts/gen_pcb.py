import pcbnew,json
from pcbnew import VECTOR2I,FromMM as M
J=json.load(open('sch_uuids.json'))
b=pcbnew.CreateEmptyBoard() if hasattr(pcbnew,'CreateEmptyBoard') else pcbnew.BOARD()
O=(100,100)
def P(x,y): return VECTOR2I(M(O[0]+x),M(O[1]+y))
ds=b.GetDesignSettings()
ds.m_TrackMinWidth=M(0.2); ds.m_MinClearance=M(0.2); ds.m_ViasMinSize=M(0.6); ds.m_MinThroughDrill=M(0.3)
ds.m_CopperEdgeClearance=M(0.3); ds.SetBoardThickness(M(1.6))
nc=ds.m_NetSettings.GetDefaultNetclass(); nc.SetTrackWidth(M(0.3)); nc.SetClearance(M(0.2)); nc.SetViaDiameter(M(0.6)); nc.SetViaDrill(M(0.3))
nets={}
for n in ['GND','+3V3','SCK','MOSI','MISO','CSN','GDO0_TX','GDO2_RX']:
    ni=pcbnew.NETINFO_ITEM(b,'/'+n); b.Add(ni); nets[n]=ni
W,H=29.0,25.0
for (a,c) in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
    s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*c)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(M(0.1)); b.Add(s)
FP='/usr/share/kicad/footprints/'
def place(ref,lib,name,x,y,val,netmap,rot=0,bottom=False):
    f=pcbnew.FootprintLoad(FP+lib+'.pretty',name)
    f.SetReference(ref); f.SetValue(val); f.SetFPIDAsString(lib+':'+name)
    f.SetPosition(P(x,y)); 
    if rot: f.SetOrientationDegrees(rot)
    b.Add(f)
    if bottom: f.Flip(P(x,y),pcbnew.FLIP_DIRECTION_LEFT_RIGHT if hasattr(pcbnew,'FLIP_DIRECTION_LEFT_RIGHT') else False)
    f.SetPath(pcbnew.KIID_PATH('/'+J['uuids'][ref])); 
    try: f.SetSheetname('Root'); f.SetSheetfile('rf433-c3.kicad_sch')
    except Exception: pass
    for p in f.Pads():
        if p.GetNumber() in netmap: p.SetNet(nets[netmap[p.GetNumber()]])
        else:
            nn=pcbnew.NETINFO_ITEM(b,'unconnected-(%s-Pin_%s-Pad%s)'%(ref,p.GetNumber(),p.GetNumber())); b.Add(nn); p.SetNet(nn)
    if ref in ('J1','J2','J3','C1'): f.Reference().SetVisible(False)
    return f
place('J1','Connector_PinSocket_2.54mm','PinSocket_1x09_P2.54mm_Vertical',9.0,3.0,'SuperMini_L',{'3':'GDO0_TX','6':'GDO2_RX'})
place('J2','Connector_PinSocket_2.54mm','PinSocket_1x09_P2.54mm_Vertical',24.24,3.0,'SuperMini_R',{'2':'GND','3':'+3V3','4':'SCK','5':'MOSI','7':'MISO','8':'CSN'})
place('J3','Connector_PinSocket_2.54mm','PinSocket_2x04_P2.54mm_Vertical',2.5,7.19,'CC1101_433MHz_2x4',{'1':'GND','2':'+3V3','3':'GDO0_TX','4':'CSN','5':'SCK','6':'MOSI','7':'MISO','8':'GDO2_RX'},bottom=True)
place('C2','Capacitor_THT','C_Disc_D3.0mm_W1.6mm_P2.50mm',1.9,4.0,'100nF',{'1':'+3V3','2':'GND'})
place('C1','Capacitor_THT','CP_Radial_D4.0mm_P1.50mm',2.6,18.4,'10uF',{'1':'+3V3','2':'GND'})
def txt(s,x,y,layer,size=1.0,rot=0,mirror=False):
    t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(P(x,y)); t.SetLayer(layer); t.SetTextSize(VECTOR2I(M(size),M(size))); t.SetTextThickness(M(0.15))
    if rot: t.SetTextAngleDegrees(rot)
    if mirror: t.SetMirrored(True)
    b.Add(t)
txt('J1',9.0,0.9,pcbnew.F_SilkS,0.8)
txt('J2',24.24,0.9,pcbnew.F_SilkS,0.8)
txt('C1',2.6,21.6,pcbnew.F_SilkS,0.8)
txt('USB-C',16.6,1.0,pcbnew.F_SilkS,0.8)
txt('2.4G ANT (keepout)',16.6,24.0,pcbnew.F_SilkS,0.8)
txt('C3/S3 SuperMini',16.6,12.0,pcbnew.F_SilkS,0.8,90)
txt('RF433-C3 revA',16.6,22.8,pcbnew.B_SilkS,0.8,0,True)
txt('<- CC1101 ANT',16.6,20.4,pcbnew.B_SilkS,0.8,0,True)
txt('433',27.3,11.0,pcbnew.F_SilkS,0.8,90)
# module outlines on Fab
def rect(x1,y1,x2,y2,layer):
    s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_RECT); s.SetStart(P(x1,y1)); s.SetEnd(P(x2,y2)); s.SetLayer(layer); s.SetWidth(M(0.1)); b.Add(s)
rect(16.62-9,3.0-2.4,16.62+9,3.0-2.4+22.52,pcbnew.F_Fab)   # C3 SuperMini envelope
rect(1.0,3.5,29.0,18.5,pcbnew.B_Fab)                        # CC1101 15x28 envelope
# keepout under ESP antenna
def poly(layerset,pts,zone):
    z=pcbnew.ZONE(b); z.SetLayerSet(layerset)
    o=z.Outline(); o.NewOutline()
    for x,y in pts: o.Append(M(O[0]+x),M(O[1]+y))
    return z
ls=pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
k=poly(ls,[(7.0,21.7),(26.5,21.7),(26.5,25),(7.0,25)],True)
k.SetIsRuleArea(True); k.SetDoNotAllowZoneFills(True) if hasattr(k,'SetDoNotAllowZoneFills') else k.SetDoNotAllowCopperPour(True); k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
k.SetZoneName('ESP_ANT_KEEPOUT'); b.Add(k)
b.Save('/tmp/stage1.kicad_pcb')
