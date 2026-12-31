#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
for entry in main kurum; do
 name=kutuphane-programi
 if [ "$entry" = kurum ]; then name=kutuphane-kurum; fi
 python3 - "$entry" "$HOME/.local/bin/$name" <<'PY'
from pathlib import Path
from shlex import quote
import sys
path=Path(sys.argv[2])
path.write_text('#!/bin/sh\ncd '+quote(str(Path.cwd()))+' || exit 1\nexec .venv/bin/python '+sys.argv[1]+'.py\n')
path.chmod(0o755)
PY
done
python3 - <<'PY'
from pathlib import Path
home=Path.home()
entry=Path('kutuphane-programi.desktop').read_text().replace('Exec=kutuphane-programi','Exec="'+str(home/'.local/bin/kutuphane-programi')+'"')
(home/'.local/share/applications/kutuphane-programi.desktop').write_text(entry)
PY
echo 'Kurum ayarları için ~/.local/bin/kutuphane-kurum çalıştırın.'
