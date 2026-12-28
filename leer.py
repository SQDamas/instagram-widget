"""Lee los seguidores y las métricas del último vídeo de cada cuenta, y los guarda en datos.json, que lee el widget.

En historial.json apunta cada lectura. De ahí salen los seguidores ganados y la comparación de cada vídeo con lo habitual.

Solo lee: no publica ni cambia nada en Instagram. Lo ejecuta cada hora .github/workflows/leer.yml.
Cada cuenta tiene su token en un secreto del repositorio (TOKEN_TRUFA, TOKEN_ARGOS...), que guarda conectar.py.
Si una cuenta falla, conserva sus últimos datos con la hora («leido») en que se leyeron.
"""
import datetime as dt
import json
import os
import pathlib
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

GRAPH = os.environ.get('GRAPH', 'https://graph.facebook.com/v27.0')   # GRAPH solo para pruebas
SALIDA = pathlib.Path(os.environ.get('SALIDA', pathlib.Path(__file__).with_name('datos.json')))
HISTORIAL = pathlib.Path(os.environ.get('HISTORIAL', pathlib.Path(__file__).with_name('historial.json')))
MADRID = ZoneInfo('Europe/Madrid')
CUENTAS = [   # clave, nombre, usuario
    ('trufa', 'Trufa', 'trufatraduce'),
    ('argos', 'Argos', 'elultimoojodeargos'),
    ('nieve', 'Nieve de Omaha', 'lanievedeomaha'),
    ('pachangol', 'Pachangol', 'pachangol'),
]
# Hora de Madrid a la que publica cada cuenta, todos los días. La segunda es la de los viernes, si es distinta.
# Si cambias la hora en el repositorio de una cuenta, cámbiala también aquí.
HORAS = {'trufa': ('19:00',), 'argos': ('20:00', '15:00'), 'nieve': ('18:00',), 'pachangol': ('20:30',)}
MARGEN = dt.timedelta(minutes=90)   # GitHub se retrasa: hasta entonces no se avisa de que falta el vídeo
METRICAS = {'views': 'visualizaciones', 'shares': 'compartidos', 'saved': 'guardados', 'reach': 'alcance',
            'ig_reels_avg_watch_time': 'visionado_ms'}
ANTERIORES = 10       # vídeos anteriores con los que se compara
MINIMO = 3            # cuántos hacen falta para poder comparar
DIAS_HISTORIAL = 9    # lecturas de seguidores que se guardan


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


def insight(media, token, metrica):
    x = get(f'{media}/insights', token, metric=metrica)['data'][0]
    return x['values'][0]['value'] if x.get('values') else x['total_value']['value']


def instante(texto):
    return dt.datetime.strptime(texto.replace('Z', '+0000'), '%Y-%m-%dT%H:%M:%S%z')


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


# ---------- cuentas ----------
def ganados(lecturas, ahora):
    """Seguidores ganados hoy (desde la medianoche de Madrid) y en 7 días. None mientras no haya lecturas de entonces."""
    actual = lecturas[-1][1]

    def desde(limite):
        previas = [n for t, n in lecturas if instante(t) <= limite]
        return actual - previas[-1] if previas else None

    medianoche = ahora.astimezone(MADRID).replace(hour=0, minute=0, second=0, microsecond=0)
    return {'hoy': desde(medianoche), 'semana': desde(ahora - dt.timedelta(days=7))}


def valor_a(muestras, horas):
    """Visualizaciones a esa edad del vídeo, entre las dos lecturas que la rodean. None si están a más de 3 horas."""
    antes = [m for m in muestras if m[0] <= horas]
    despues = [m for m in muestras if m[0] >= horas]
    if not antes or not despues:
        return None
    (h0, v0), (h1, v1) = antes[-1], despues[0]
    if h1 - h0 > 3:
        return None
    return v0 if h1 == h0 else v0 + (v1 - v0) * (horas - h0) / (h1 - h0)


def comparar(horas, vistas, anteriores):
    """Compara con la mediana de los vídeos anteriores (la media se dispara con un solo viral).

    'edad': con lo que llevaban esos vídeos a las mismas horas de publicarse. Necesita MINIMO vídeos seguidos desde el principio.
    'total': mientras tanto, con lo que han acumulado hasta hoy; un vídeo reciente sale casi siempre por debajo de 1.
    """
    if vistas is None:
        return None
    iguales = [v for v in (valor_a(a['muestras'], horas) for a in anteriores) if v is not None]
    totales = [a['muestras'][-1][1] for a in anteriores if a['muestras'] and a['muestras'][-1][0] >= 48]
    for modo, valores in (('edad', iguales), ('total', totales)):
        if len(valores) >= MINIMO and statistics.median(valores) > 0:
            habitual = statistics.median(valores)
            return {'modo': modo, 'veces': round(vistas / habitual, 2), 'habitual': round(habitual), 'videos': len(valores)}
    return None


def falta_video(clave, ultimo, ahora):
    """Fecha y hora del vídeo que ya debería haber salido y no está, o None."""
    local = ahora.astimezone(MADRID)
    for atras in range(3):
        dia = local.date() - dt.timedelta(days=atras)
        horas = HORAS[clave]
        hora = dt.time.fromisoformat(horas[-1] if dia.weekday() == 4 else horas[0])
        previsto = dt.datetime.combine(dia, hora, MADRID)
        if ahora >= previsto + MARGEN:
            return None if ultimo and ultimo.astimezone(MADRID).date() >= dia else iso(previsto)
    return None


def leer(clave, usuario, token, hist, ahora):
    """Devuelve (datos, avisos) y apunta la lectura en hist."""
    ig = get('me', token, fields='instagram_business_account{id,username,followers_count}').get('instagram_business_account')
    if not ig:
        raise Fallo('la página del token no tiene Instagram vinculado')
    if ig['username'].lower() != usuario:
        raise Fallo(f"el token es de @{ig['username']}")
    lista = get(f"{ig['id']}/media", token, limit=50,
                fields='id,caption,timestamp,permalink,media_type,like_count,comments_count').get('data', [])
    videos = sorted((m for m in lista if m.get('media_type') == 'VIDEO'), key=lambda m: m['timestamp'], reverse=True)
    videos = videos[:ANTERIORES + 1]

    limite = ahora - dt.timedelta(days=DIAS_HISTORIAL)
    seguidores = [x for x in hist.get('seguidores', []) if instante(x[0]) >= limite] + [[iso(ahora), ig['followers_count']]]
    muestras, avisos = {}, []
    for v in videos:
        horas = round((ahora - instante(v['timestamp'])).total_seconds() / 3600, 2)
        previas = hist.get('videos', {}).get(v['id'], [])
        try:
            vistas = insight(v['id'], token, 'views')
        except (Fallo, KeyError, IndexError) as e:   # sin permiso, o recién publicado
            avisos.append(f"sin visualizaciones en {v['permalink']}: {e}")
            vistas = None
        if vistas is not None:
            if previas and previas[-1][0] > 72:   # pasados tres días basta con la última lectura
                previas = previas[:-1]
            previas = previas + [[horas, vistas]]
        muestras[v['id']] = previas
        v.update(vistas=vistas, horas=horas)
    hist.update(seguidores=seguidores, videos=muestras)

    ultimo = videos[0] if videos else None
    datos = {'seguidores': ig['followers_count'], 'ganados': ganados(seguidores, ahora),
             'falta': falta_video(clave, instante(ultimo['timestamp']) if ultimo else None, ahora), 'video': None}
    if ultimo:
        titulo = next((s.strip() for s in (ultimo.get('caption') or '').splitlines() if s.strip()), '')
        video = {'titulo': titulo[:90], 'enlace': ultimo['permalink'], 'fecha': iso(instante(ultimo['timestamp'])),
                 'likes': ultimo.get('like_count'), 'comentarios': ultimo.get('comments_count'),
                 'visualizaciones': ultimo['vistas']}
        for metrica, nombre in METRICAS.items():
            if metrica != 'views':
                try:
                    video[nombre] = insight(ultimo['id'], token, metrica)
                except (Fallo, KeyError, IndexError):
                    video[nombre] = None
        video['comparacion'] = comparar(ultimo['horas'], ultimo['vistas'], [{'muestras': muestras[v['id']]} for v in videos[1:]])
        datos['video'] = video
    # visualizaciones de los últimos vídeos, del más antiguo al último
    datos['ultimos'] = [muestras[v['id']][-1][1] for v in reversed(videos) if muestras[v['id']]]
    return datos, avisos


def cargar(ruta):
    try:
        return json.loads(ruta.read_text('utf-8'))
    except FileNotFoundError:
        return {}


def main():
    if not any(os.environ.get(f'TOKEN_{c[0].upper()}') for c in CUENTAS):
        print('::warning::Aún no hay tokens: ejecuta conectar.command (ver README.md).')
        return
    ahora = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    antes = {c['clave']: c for c in cargar(SALIDA).get('cuentas', [])}
    historial = cargar(HISTORIAL)
    cuentas, bien = [], 0
    for clave, nombre, usuario in CUENTAS:
        cuenta = {'clave': clave, 'nombre': nombre, 'usuario': usuario}
        token = os.environ.get(f'TOKEN_{clave.upper()}', '').strip()
        try:
            if not token:
                raise Fallo('falta su token: ejecuta conectar.command')
            datos, avisos = leer(clave, usuario, token, historial.setdefault(clave, {}), ahora)
            cuenta.update(datos, leido=iso(ahora))
            bien += 1
            print(f'{nombre}: {datos}')
            for a in avisos[:1]:
                print(f'::warning::{nombre}: {a}' + (f' (y {len(avisos) - 1} más)' if len(avisos) > 1 else ''))
        except (Fallo, KeyError) as e:
            print(f'::warning::{nombre}: {e}')
            viejo = antes.get(clave, {})
            cuenta.update({k: viejo.get(k) for k in ('seguidores', 'ganados', 'falta', 'video', 'ultimos', 'leido')})
        cuentas.append(cuenta)
    if not bien:
        sys.exit('No se pudo leer ninguna cuenta: los datos quedan como estaban.')
    SALIDA.write_text(json.dumps({'actualizado': iso(ahora), 'cuentas': cuentas}, ensure_ascii=False, indent=1) + '\n', 'utf-8')
    HISTORIAL.write_text(json.dumps(historial, separators=(',', ':')) + '\n', 'utf-8')


if __name__ == '__main__':
    main()
