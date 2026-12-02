#!/bin/sh
# Crea el archivo de contraseñas con un usuario por rol. Pide cada clave por
# teclado: ninguna queda en el repositorio (descuento de -10 puntos).
# Uso: sh broker/crear_usuarios.sh /etc/mosquitto/passwd
set -e
archivo="${1:?ruta del archivo passwd}"
primero=1
for usuario in nodo backend agente lider bridge; do
  if [ $primero = 1 ]; then
    mosquitto_passwd -c "$archivo" "$usuario"
    primero=0
  else
    mosquitto_passwd "$archivo" "$usuario"
  fi
done
echo "Listo: $archivo. Pongan las mismas claves en el .env de cada máquina."
