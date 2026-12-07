#!/usr/bin/env bash
# Chequeo previo a la demo: ¿está todo arriba? Uso (en el PC): bash tools/chequeo_previo.sh [host_raspberry]
# No modifica nada. Termina con código 1 si algo falla.
PI="${1:-kali.local}"; FALLAS=0
ok()   { printf "  \033[32mOK\033[0m   %s\n" "$1"; }
mal()  { printf "  \033[31mFALLA\033[0m %s\n" "$1"; FALLAS=$((FALLAS+1)); }
chk()  { if eval "$2" >/dev/null 2>&1; then ok "$1"; else mal "$1"; fi; }
echo "Raspberry ($PI)"
chk "responde por SSH"                    "ssh -o BatchMode=yes -o ConnectTimeout=5 kali@$PI true"
for s in mosquitto micro-backend micro-puente; do chk "servicio $s activo" "ssh -o BatchMode=yes kali@$PI systemctl is-active --quiet $s"; done
chk "Nano en /dev/ttyACM0"                "ssh -o BatchMode=yes kali@$PI test -e /dev/ttyACM0"
chk "LoRa-E5 en /dev/ttyUSB0"             "ssh -o BatchMode=yes kali@$PI test -e /dev/ttyUSB0"
chk "sin bajo voltaje reciente"           "! ssh -o BatchMode=yes kali@$PI 'dmesg | tail -50 | grep -qi undervoltage'"
echo "PC"
chk "mosquitto (brew services)"          "brew services list | grep -q 'mosquitto *started'"
chk "backend en :8000"                    "curl -s -m 3 localhost:8000/api/salud | grep -q '\"backend\":\"ok\"'"
chk "LoRa-E5 conectado"                   "ls /dev/cu.usbserial-*"
echo "Sistema (según /api/estado del PC)"
ESTADO=$(curl -s -m 3 localhost:8000/api/estado)
chk "n1 en línea"                         "echo '$ESTADO' | python3 -c \"import sys,json; assert json.load(sys.stdin)['nodos']['n1']['en_linea']\""
chk "n2 en línea (llega por LoRa)"        "echo '$ESTADO' | python3 -c \"import sys,json; assert json.load(sys.stdin)['nodos']['n2']['en_linea']\""
chk "líder = raspberry y con latido"      "echo '$ESTADO' | python3 -c \"import sys,json; l=json.load(sys.stdin)['lider']; assert l['lider']=='raspberry' and l['vivo']\""
chk "bridge: backend de la Raspberry ve a n2" "curl -s -m 4 http://$PI:8000/api/estado | python3 -c \"import sys,json; assert json.load(sys.stdin)['nodos']['n2']['en_linea']\""
chk "internet"                            "curl -s -m 5 -o /dev/null https://huggingface.co"
echo
[ $FALLAS -eq 0 ] && echo "Todo listo para la demo." || { echo "$FALLAS comprobación(es) fallaron."; exit 1; }
