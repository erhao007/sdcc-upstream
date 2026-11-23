#!/usr/bin/env python3
"""APP-03/E4 physical Flash read regression; simulator evidence is E2 only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

MODES=(('small',()),('large',('--model-large',)),
       ('stack-auto',('--stack-auto',)),('large-stack-auto',('--model-large','--stack-auto')))
HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def run(command,cwd,log,stdin=None):
    result=subprocess.run(list(map(str,command)),cwd=cwd,input=stdin,text=True,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
    log.write_text(result.stdout)
    assert result.returncode==0, str(log)+': '+result.stdout[-1800:]
    return result.stdout
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--toolchain',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();prefix=args.toolchain.resolve();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    compiler=prefix/'bin/sdcc';sim=prefix/'bin/ucsim_51'
    report={'result':'RUNNING','evidence':'E2 CPU plus hardware-derived instruction gate; not IAP/CAN/board acceptance',
            'inputs':{str(HERE/n):sha(HERE/n) for n in ('high-code-read.c','high-code-read-upper.c','check-high-code-read.py')},
            'tools':{str(s):sha(s) for s in (compiler,sim)},'cases':[],'commands':[]}
    try:
        for profile,location in (('physical','0xFE0000'),('logical-compat','0x1000')):
            for name,flags in MODES:
                folder=out/(profile+'-'+name);folder.mkdir()
                common=[compiler,'-mstc32','--model-small',*flags,'--opt-code-size','--data-loc','0x38','--code-loc',location]
                objects=[]
                for source,segment in (('high-code-read.c',()),('high-code-read-upper.c',('--codeseg','HI_READ'))):
                    obj=folder/(Path(source).stem+'.rel');command=[*common,*segment,'-c',HERE/source,'-o',obj]
                    report['commands'].append(list(map(str,command)));run(command,folder,obj.with_suffix('.log'));objects.append(obj)
                image=folder/'firmware.ihx';command=[*common,'-Wl-bHI_READ=0xFF3000',*objects,'-o',image]
                report['commands'].append(list(map(str,command)));run(command,folder,folder/'link.log')
                mapping=image.with_suffix('.map').read_text();symbol=re.search(r'^C:\s+([0-9A-F]{8})\s+_high_code_done\b',mapping,re.M);assert symbol
                asm=objects[1].with_suffix('.asm').read_text();body=asm.split('_upper_read:',1)[1].split('\n\teret',1)[0]
                if profile=='physical':
                    assert not re.search(r'\bmovc\b',body),'legacy MOVC cannot implement the board physical far CODE read'
                    assert re.search(r'\bmov\s+a,@dpx',body),'missing linear physical Flash read'
                else:assert re.search(r'\bmovc\b',body),'logical separate-code model changed'
                script=('set error unknown_code on\nset opt selfjump_stop 0\nfill xram 0x100 0xfff 0xa5\n'
                        'break xram w 0xff0\nbreak 0x'+symbol[1]+'\nrun '+location+'\n'
                        'dump xram 0xf800 0xf807\ndump xram 0xd00 0xfff\nquit\n')
                (folder/'ucsim.cmd').write_text(script)
                command=[sim,'-t251','-c','-','-S',f'in={os.devnull},out=-',image.name]
                report['commands'].append(list(map(str,command)));text=run(command,folder,folder/'ucsim.log',script)
                memory={}
                for line in text.splitlines():
                    m=re.match(r'^0x([0-9A-Fa-f]+)\s+((?:[0-9A-Fa-f]{2}\s+){0,7}[0-9A-Fa-f]{2})\b',line)
                    if m:
                        for i,value in enumerate(bytes.fromhex(m[2])):memory[int(m[1],16)+i]=value
                verdict=bytes(memory.get(a,0) for a in range(0xf800,0xf808))
                assert verdict[:2]==b'HC' and verdict[4:]==b'\0\0\xa5\x5a',verdict.hex()
                assert int.from_bytes(verdict[2:4],'little')==31,verdict.hex()
                assert all(memory.get(a)==0xa5 for a in range(0xd00,0x1000)),'stack guard changed'
                assert not re.search('unknown instruction|invalid instruction|stack overflow',text,re.I)
                report['cases'].append({'profile':profile,'model':name,'result':'PASS','checks':31,
                                        'image_sha256':sha(image),'verdict_hex':verdict.hex()})
        report['result']='PASS'
    except BaseException as exc:
        report['result']='FAIL';report['error']=str(exc);raise
    finally:
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'cases':len(report['cases']),'error':report.get('error')}),flush=True)
if __name__=='__main__':main()
