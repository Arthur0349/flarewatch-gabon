#!/bin/bash
# Double-click on the Mac: opens the Nightfire download session (tools/vnf_session.py ).
cd "$(dirname "$0")/.." || exit 1
python3 tools/vnf_session.py  "$@"
echo; read -n 1 -s -r -p "Session terminée. Appuie sur une touche pour fermer."
