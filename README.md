# Datos de Instagram para el widget

Cada hora, el flujo **Leer Instagram** lee cuatro cuentas (Trufa, Argos, Nieve de Omaha y Pachangol) y guarda en [`datos.json`](datos.json) los datos que lee el widget del iPhone:

- **Seguidores** y los ganados hoy y en 7 días.
- **Último vídeo:** visualizaciones, «me gusta», comentarios, compartidos, guardados, alcance y tiempo medio de visionado.
- **Comparación** (`veces`) con la mediana de los 10 vídeos anteriores. Con `modo: edad` compara a las mismas horas de publicarse; hasta tener 3 vídeos seguidos desde el principio usa `modo: total`, que compara con lo acumulado por los anteriores.
- **Falta** (`falta`): la hora a la que debía salir un vídeo que 90 minutos después no está. Las horas están en `HORAS`, en `leer.py`; si cambias la de una cuenta, cámbiala también ahí.

`historial.json` guarda las lecturas anteriores, de las que salen los seguidores ganados y la comparación.

El repositorio es público para que el widget pueda leerlo sin contraseña. Los tokens son secretos de GitHub y solo sirven para leer.

## Conectar las cuentas (una sola vez)

La clave y los tokens se pegan en el Terminal, nunca en un chat ni en un archivo.

1. **App de Meta.** En [developers.facebook.com/apps](https://developers.facebook.com/apps), crea una app nueva, por ejemplo «Widget métricas», con el caso de uso «Administrar mensajes y contenido en Instagram». Es aparte de las que publican, para no tocar sus tokens.
2. **Permisos.** En el caso de uso, pestaña de la API con inicio de sesión con Facebook, añade `instagram_basic`, `instagram_manage_insights`, `pages_read_engagement`, `pages_show_list` y `business_management`. No añadas `instagram_content_publish`.
3. **Token.** En el [Explorador de la API Graph](https://developers.facebook.com/tools/explorer), elige esa app y «Token de acceso de usuario», marca los cinco permisos y pulsa «Generate Access Token». Da acceso a las **cuatro** páginas de Facebook y a sus cuentas de Instagram. El token dura una hora.
4. **Guardarlo.** Con el repositorio clonado en el Mac, doble clic en `conectar.command`. Pide el identificador de la app, su clave secreta y el token, guarda los secretos y lanza la primera lectura.

Meta limita el acceso a los datos a unos 90 días. La herramienta dice hasta cuándo; para renovarlo, repite los pasos 3 y 4.

## Si algo falla

- **Faltan las visualizaciones:** al token le falta `instagram_manage_insights`, o el vídeo es muy reciente.
- **Una cuenta no se actualiza:** el aviso sale en Actions › Leer Instagram. Mientras tanto se conservan sus últimos datos.
