import argparse,json
from pathlib import Path
from .router import route
p=argparse.ArgumentParser()
p.add_argument("input",type=Path)
p.add_argument("--seconds",type=float,default=10)
p.add_argument("--output",type=Path,required=True)
a=p.parse_args()
a.output.write_text(json.dumps(route(json.loads(a.input.read_text()),a.seconds),indent=2))
