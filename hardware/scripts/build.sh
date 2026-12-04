set -e
cd "$(dirname "$0")"
python3 gen_sch.py; python3 gen_pcb.py
python3 -c "import pcbnew;b=pcbnew.LoadBoard('/tmp/stage1.kicad_pcb');pcbnew.ExportSpecctraDSN(b,'/tmp/r.dsn')"
rm -f /tmp/r.ses; timeout 300 xvfb-run -a java -jar /tmp/fr/fr19.jar -de /tmp/r.dsn -do /tmp/r.ses -mp 20 >/tmp/fr.log 2>&1
python3 finish_pcb.py 2>&1 | grep -v assert || true
cd ../kicad; kicad-cli sch erc --severity-all -o erc.rpt rf433-c3.kicad_sch >/dev/null; tail -1 erc.rpt
kicad-cli pcb drc --severity-all --schematic-parity -o drc.rpt rf433-c3.kicad_pcb >/dev/null; grep -E "^\[|\*\* Found" drc.rpt | sort | uniq -c
