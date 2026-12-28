"""Guarda en GitHub los tokens de solo lectura de las cuatro cuentas. Se ejecuta una vez, y otra si algún día caducan.

Pide en el Terminal el identificador y la clave secreta de la app de Meta del widget, y un token del Explorador de la API Graph.
Saca de él el token de cada página y lo guarda como secreto del repositorio con `gh`. Ningún token sale en pantalla.
"""
import datetime as dt
import getpass
import os
import re
import shutil
import subprocess
import sys

import leer

REPO = os.environ.get('REPO', 'SQDamas/instagram-widget')
PERMISOS = {'instagram_basic', 'instagram_manage_insights', 'pages_read_engagement', 'pages_show_list'}


def get(ruta, token, **params):
    try:
        return leer.get(ruta, token, **params)
    except leer.Fallo as e:
        sys.exit(f'\nMeta respondió {e}\nSi el token ha caducado (dura una hora), genera otro y vuelve a empezar.')


def main():
    gh = shutil.which('gh') or '/opt/homebrew/bin/gh'
    if not os.path.exists(gh):
        sys.exit('No encuentro la CLI de GitHub (gh). Instálala con: brew install gh')
    print('== Conectar las cuatro cuentas con', REPO, '==')
    app = input('1/3 Identificador de la app del widget: ').strip()
    if not re.fullmatch(r'[0-9]{10,20}', app):
        sys.exit('\nEl identificador de la app son solo números.')
    secreto = getpass.getpass('2/3 Clave secreta de la app (no se ve al pegarla): ').strip()
    if not re.fullmatch(r'[0-9a-f]{32}', secreto):
        sys.exit('\nEsa no es la clave secreta: son 32 letras y números. Pulsa «Mostrar» antes de copiarla.')
    corto = getpass.getpass('3/3 Token del Explorador de la API Graph (no se ve al pegarlo): ').strip()
    if not corto:
        sys.exit('Falta el token.')

    largo = get('oauth/access_token', corto, grant_type='fb_exchange_token', client_id=app, client_secret=secreto,
                fb_exchange_token=corto)['access_token']
    info = get('debug_token', f'{app}|{secreto}', input_token=largo).get('data', {})
    faltan = PERMISOS - set(info.get('scopes') or [])
    if faltan:
        sys.exit(f"\nAl token le faltan permisos: {', '.join(sorted(faltan))}. Márcalos en el Explorador y genera otro.")
    paginas = get('me/accounts', largo, limit=100, fields='access_token,instagram_business_account{username}').get('data', [])
    tokens = {p['instagram_business_account'].get('username', '').lower(): p['access_token']
              for p in paginas if p.get('instagram_business_account')}

    sin = []
    for clave, nombre, usuario in leer.CUENTAS:
        if usuario not in tokens:
            sin.append(f'{nombre} (@{usuario})')
            continue
        r = subprocess.run([gh, 'secret', 'set', f'TOKEN_{clave.upper()}', '--repo', REPO], input=tokens[usuario],
                           text=True, capture_output=True)
        if r.returncode:
            sys.exit(f'\nNo pude guardar el secreto de {nombre} en GitHub: {r.stderr.strip()}')
        print(f'✓ {nombre} (@{usuario})')
    if info.get('data_access_expires_at'):
        print('Acceso a los datos hasta el', dt.datetime.fromtimestamp(info['data_access_expires_at']).strftime('%d/%m/%Y'))
    if sin:
        sys.exit(f"\nEl token no ve: {', '.join(sin)}. Genera otro dando acceso a sus páginas de Facebook y repite.")
    r = subprocess.run([gh, 'workflow', 'run', 'leer.yml', '--repo', REPO], text=True, capture_output=True)
    print('Listo. ' + ('Primera lectura en marcha.' if not r.returncode else 'Lánzala en GitHub: Actions › Leer Instagram › Run workflow.'))


if __name__ == '__main__':
    main()
