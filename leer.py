"""Lee seguidores y visualizaciones y «me gusta» del último vídeo de cada cuenta, y los guarda en datos.json.

Solo lee: no publica ni cambia nada en Instagram. Lo ejecuta cada hora .github/workflows/leer.yml.
Cada cuenta tiene su token en un secreto del repositorio (TOKEN_TRUFA, TOKEN_ARGOS...), que guarda conectar.py.
Si una cuenta falla, conserva sus últimos datos con la hora («leido») en que se leyeron.
"""
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

GRAPH = os.environ.get('GRAPH', 'https://graph.facebook.com/v27.0')   # GRAPH solo para pruebas
SALIDA = pathlib.Path(os.environ.get('SALIDA', pathlib.Path(__file__).with_name('datos.json')))
CUENTAS = [   # clave, nombre, usuario
    ('trufa', 'Trufa', 'trufatraduce'),
    ('argos', 'Argos', 'elultimoojodeargos'),
    ('nieve', 'Nieve de Omaha', 'lanievedeomaha'),
    ('pachangol', 'Pachangol', 'pachangol'),
]


class Fallo(Exception):
    pass


def get(ruta, token, **params):
    url = f'{GRAPH}/{ruta}?' + urllib.parse.urlencode({**params, 'access_token': token})
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            mensaje = json.load(e)['error']['message']
        except Exception:
            mensaje = 'sin detalle'
        raise Fallo(f'{e.code}: {mensaje}') from None
    except (OSError, ValueError) as e:
        raise Fallo(f'sin respuesta válida ({type(e).__name__})') from None


def visualizaciones(media, token):
    x = get(f'{media}/insights', token, metric='views')['data'][0]
    return x['values'][0]['value'] if x.get('values') else x['total_value']['value']


def leer(usuario, token):
    """Devuelve (datos, avisos)."""
    ig = get('me', token, fields='instagram_business_account{id,username,followers_count}').get('instagram_business_account')
    if not ig:
        raise Fallo('la página del token no tiene Instagram vinculado')
    if ig['username'].lower() != usuario:
        raise Fallo(f"el token es de @{ig['username']}")
    datos, avisos = {'seguidores': ig['followers_count'], 'video': None}, []
    lista = get(f"{ig['id']}/media", token, limit=25,
                fields='id,caption,timestamp,permalink,media_type,like_count').get('data', [])
    videos = [m for m in lista if m.get('media_type') == 'VIDEO']
    if videos:
        v = max(videos, key=lambda m: m['timestamp'])
        try:
            vistas = visualizaciones(v['id'], token)
        except (Fallo, KeyError, IndexError) as e:   # sin permiso, o recién publicado
            vistas = None
            avisos.append(f'sin visualizaciones: {e}')
        titulo = next((s.strip() for s in (v.get('caption') or '').splitlines() if s.strip()), '')
        datos['video'] = {'titulo': titulo[:90], 'enlace': v['permalink'], 'fecha': v['timestamp'],
                          'visualizaciones': vistas, 'likes': v.get('like_count')}
    return datos, avisos


def main():
    if not any(os.environ.get(f'TOKEN_{c[0].upper()}') for c in CUENTAS):
        print('::warning::Aún no hay tokens: ejecuta conectar.command (ver README.md).')
        return
    ahora = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    try:
        antes = {c['clave']: c for c in json.loads(SALIDA.read_text('utf-8'))['cuentas']}
    except (OSError, ValueError, KeyError):
        antes = {}
    cuentas, bien = [], 0
    for clave, nombre, usuario in CUENTAS:
        cuenta = {'clave': clave, 'nombre': nombre, 'usuario': usuario}
        token = os.environ.get(f'TOKEN_{clave.upper()}', '').strip()
        try:
            if not token:
                raise Fallo('falta su token: ejecuta conectar.command')
            datos, avisos = leer(usuario, token)
            cuenta.update(datos, leido=ahora)
            bien += 1
            print(f"{nombre}: {datos}")
            for a in avisos:
                print(f'::warning::{nombre}: {a}')
        except (Fallo, KeyError) as e:
            print(f'::warning::{nombre}: {e}')
            viejo = antes.get(clave, {})
            cuenta.update({k: viejo.get(k) for k in ('seguidores', 'video', 'leido')})
        cuentas.append(cuenta)
    if not bien:
        sys.exit('No se pudo leer ninguna cuenta: datos.json queda como estaba.')
    SALIDA.write_text(json.dumps({'actualizado': ahora, 'cuentas': cuentas}, ensure_ascii=False, indent=1) + '\n', 'utf-8')


if __name__ == '__main__':
    main()
