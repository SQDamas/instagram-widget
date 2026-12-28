"""python3 -m unittest discover pruebas"""
import datetime as dt
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import leer

UTC = dt.timezone.utc


def t(texto):
    return leer.instante(texto)


class Pruebas(unittest.TestCase):
    def test_ganados(self):
        ahora = t('2026-12-28T12:00:00Z')
        lec = [['2026-12-28T10:00:00Z', 5], ['2026-12-28T12:00:00Z', 9]]
        self.assertEqual(leer.ganados(lec, ahora), {'hoy': None, 'semana': None})
        # la medianoche de Madrid son las 23:00 UTC
        lec = [['2026-12-21T11:30:00Z', 1], ['2026-12-27T22:50:00Z', 4], ['2026-12-27T23:20:00Z', 6]] + lec[1:]
        self.assertEqual(leer.ganados(lec, ahora), {'hoy': 5, 'semana': 8})

    def test_comparar(self):
        recta = lambda k: {'muestras': [[h, h * k] for h in range(0, 60)]}
        r = leer.comparar(10.5, 210, [recta(10), recta(10), recta(500)])
        self.assertEqual((r['modo'], r['veces'], r['habitual']), ('edad', 2.0, 105))
        viejos = [{'muestras': [[200, n]]} for n in (100, 300, 400)]
        r = leer.comparar(10, 150, viejos)
        self.assertEqual((r['modo'], r['veces']), ('total', 0.5))
        self.assertIsNone(leer.comparar(10, 150, viejos[:2]))
        self.assertIsNone(leer.comparar(10, None, viejos))
        self.assertIsNone(leer.valor_a([[1, 5], [9, 50]], 5))   # hueco de 8 horas

    def test_falta(self):
        f = leer.falta_video
        ayer = t('2026-12-27T18:17:00Z')
        self.assertIsNone(f('trufa', ayer, t('2026-12-28T19:20:00Z')))        # 20:20, dentro del margen
        self.assertEqual(f('trufa', ayer, t('2026-12-28T19:31:00Z')), '2026-12-28T18:00:00Z')
        self.assertIsNone(f('trufa', t('2026-12-28T18:17:00Z'), t('2026-12-28T19:31:00Z')))
        self.assertEqual(f('trufa', t('2026-12-26T18:17:00Z'), t('2026-12-28T09:00:00Z')), '2026-12-27T18:00:00Z')
        self.assertEqual(f('argos', t('2026-12-31T19:12:00Z'), t('2027-01-01T16:00:00Z')), '2027-01-01T14:00:00Z')  # viernes
        self.assertEqual(f('trufa', None, t('2027-07-10T19:00:00Z')), '2027-07-10T17:00:00Z')   # horario de verano

    def test_leer(self):
        def get(ruta, token, **p):
            if ruta == 'me':
                return {'instagram_business_account': {'id': '9', 'username': 'trufatraduce', 'followers_count': 12}}
            if ruta == '9/media':
                return {'data': [{'id': str(d), 'caption': '\nHola\nx', 'timestamp': f'2026-12-{d}T18:00:00+0000', 'permalink': 'p',
                                  'media_type': 'IMAGE' if d == 28 else 'VIDEO', 'like_count': 7} for d in range(20, 29)]}
            if p['metric'] == 'reach':
                raise leer.Fallo('no')
            return {'data': [{'values': [{'value': 50 if ruta.startswith('27') else 100}]}]}
        hist = {}
        with mock.patch.object(leer, 'get', get):
            d, avisos = leer.leer('trufa', 'trufatraduce', 'T', hist, t('2026-12-28T12:00:00Z'))
            leer.leer('trufa', 'trufatraduce', 'T', hist, t('2026-12-28T13:00:00Z'))
        v = d['video']
        self.assertEqual((v['titulo'], v['visualizaciones'], v['alcance'], v['compartidos'], v['fecha']),
                         ('Hola', 50, None, 50, '2026-12-27T18:00:00Z'))
        self.assertEqual(v['comparacion'], {'modo': 'total', 'veces': 0.5, 'habitual': 100, 'videos': 6})
        self.assertEqual(d['ultimos'], [100] * 7 + [50])
        self.assertEqual((avisos, d['falta']), ([], None))
        self.assertEqual(len(hist['videos']['27']), 2)
        self.assertEqual(len(hist['videos']['20']), 1)
        self.assertEqual(len(hist['seguidores']), 2)


if __name__ == '__main__':
    unittest.main()
