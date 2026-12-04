import re,uuid,json
L='/usr/share/kicad/symbols/'
def U(): return str(uuid.uuid4())
def extract(lib,name):
    t=open(L+lib+'.kicad_sym').read()
    i=t.index('(symbol "%s"'%name); d=0
    for j in range(i,len(t)):
        if t[j]=='(':d+=1
        elif t[j]==')':
            d-=1
            if d==0: break
    s=t[i:j+1]
    return s.replace('(symbol "%s"'%name,'(symbol "%s:%s"'%(lib,name),1)
def pins(symtxt):
    # returns {num:(x,y)} endpoint in symbol coords
    r={}
    for m in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]+)"',symtxt,re.S):
        r[m.group(4)]=(float(m.group(1)),float(m.group(2)))
    return r
libs={}
need=[('Connector_Generic','Conn_01x09'),('Connector_Generic','Conn_02x04_Odd_Even'),('Device','C'),('Device','C_Polarized')]
for a,b in need: libs[a+':'+b]=extract(a,b)
ROOT=U()
parts=[ # ref, lib_id, value, footprint, x,y, netmap
 ('J1','Connector_Generic:Conn_01x09','SuperMini_L','Connector_PinSocket_2.54mm:PinSocket_1x09_P2.54mm_Vertical',60.96,81.28,
   {'3':'GDO0_TX','6':'GDO2_RX'}),
 ('J2','Connector_Generic:Conn_01x09','SuperMini_R','Connector_PinSocket_2.54mm:PinSocket_1x09_P2.54mm_Vertical',60.96,129.54,
   {'2':'GND','3':'+3V3','4':'SCK','5':'MOSI','7':'MISO','8':'CSN'}),
 ('J3','Connector_Generic:Conn_02x04_Odd_Even','CC1101_433MHz_2x4','Connector_PinSocket_2.54mm:PinSocket_2x04_P2.54mm_Vertical',149.86,101.6,
   {'1':'GND','2':'+3V3','3':'GDO0_TX','4':'CSN','5':'SCK','6':'MOSI','7':'MISO','8':'GDO2_RX'}),
 ('C1','Device:C_Polarized','10uF','Capacitor_THT:CP_Radial_D4.0mm_P1.50mm',200.66,90.17,{'1':'+3V3','2':'GND'}),
 ('C2','Device:C','100nF','Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm',220.98,90.17,{'1':'+3V3','2':'GND'}),
]
out=[]; uu={}
for ref,lid,val,fp,x,y,nm in parts:
    u=U(); uu[ref]=u
    pp=pins(libs[lid])
    ps=''.join('(pin "%s" (uuid "%s"))'%(n,U()) for n in pp)
    out.append(f'''(symbol (lib_id "{lid}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{u}")
 (property "Reference" "{ref}" (at {x} {y-14} 0) (effects (font (size 1.27 1.27))))
 (property "Value" "{val}" (at {x} {y+14} 0) (effects (font (size 1.27 1.27))))
 (property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))
 (property "Datasheet" "" (at {x} {y} 0) (effects (font (size 1.27 1.27)) hide))
 {ps}
 (instances (project "rf433-c3" (path "/{ROOT}" (reference "{ref}") (unit 1)))))''')
    for n,(px,py) in pp.items():
        X=round(x+px,2); Y=round(y-py,2)
        if n in nm:
            ang=180 if px<0 else 0
            out.append(f'(label "{nm[n]}" (at {X} {Y} {ang}) (effects (font (size 1.27 1.27)) (justify {"right" if ang==180 else "left"} bottom)) (uuid "{U()}"))')
        else:
            out.append(f'(no_connect (at {X} {Y}) (uuid "{U()}"))')
notes=["RF433-C3: ESP32-C3 SuperMini (S3 SuperMini compatible) + CC1101 433MHz 2x4 module",
"CC1101 pinout (E07-M1101D / common green module): 1 GND 2 VCC 3 GDO0 4 CSN 5 SCK 6 MOSI 7 MISO 8 GDO2",
"C3 GPIO: SCK=4 MOSI=3 MISO=1 CSN=0 GDO0(TX)=7 GDO2(RX)=10 | S3 GPIO: SCK=13 MOSI=12 MISO=10 CSN=9 GDO0=1 GDO2=4",
"C1/C2 place close to J3 pin2 (VCC). CC1101 powered from SuperMini 3V3. 5V pin not used."]
for i,n in enumerate(notes):
    out.append(f'(text "{n}" (exclude_from_sim no) (at 30 {170+i*5} 0) (effects (font (size 1.5 1.5)) (justify left bottom)) (uuid "{U()}"))')
sch=f'''(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{ROOT}") (paper "A4")
(title_block (title "RF433-C3 433MHz RF gateway adapter") (date "2026-11-03") (rev "A"))
(lib_symbols {' '.join(libs.values())})
{chr(10).join(out)}
(sheet_instances (path "/" (page "1"))))'''
open('../kicad/rf433-c3.kicad_sch','w').write(sch)
json.dump({'root':ROOT,'uuids':uu},open('sch_uuids.json','w'))
