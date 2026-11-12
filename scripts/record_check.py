"""Run an actual local command and retain its exit status and combined output."""
import argparse,json,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--log',type=Path,required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
cmd=a.command[1:] if a.command[:1]==['--'] else a.command
if not cmd:p.error('command required')
a.log.parent.mkdir(parents=True,exist_ok=True)
with a.log.open('w') as output:r=subprocess.run(cmd,stdout=output,stderr=subprocess.STDOUT,text=True)
a.log.with_suffix('.command.json').write_text(json.dumps({'command':cmd,'exit_code':r.returncode,'log':str(a.log)},indent=2)+'\n')
print(a.log.read_text()[-2500:]);raise SystemExit(r.returncode)
