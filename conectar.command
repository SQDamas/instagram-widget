#!/bin/bash
# Doble clic para conectar las cuatro cuentas de Instagram con el repositorio (ver README.md).
cd "$(dirname "$0")" || exit 1
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" /usr/bin/python3 conectar.py
echo
read -n 1 -s -r -p "Pulsa una tecla para cerrar esta ventana"
