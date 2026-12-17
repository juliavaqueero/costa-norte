# Costa Norte: qué falta para poder ganar dinero

## Hecho
- Mapa y fotos aéreas del Instituto Geográfico Nacional (PNOA): licencia CC BY 4.0, uso comercial permitido citando la fuente.
- Tipografías dentro de la propia página: no se envía la IP de los visitantes a Google.
- SkylineWebcams solo se enlaza, no se muestra su imagen.
- Aviso legal, privacidad, cookies y procedimiento de retirada de cámaras, en el pie de la página.
- La web no usa cookies, así que no necesita banner de cookies.
- Playas colocadas sobre la arena con el Nomenclátor Geográfico del IGN: «Cómo llegar», los aparcamientos y el parte de surf usan ese punto.
- Vista previa al compartir por WhatsApp o redes (`og.jpg`) en la portada y en `anunciate.html`.
- Aparcamientos de OpenStreetMap ya calculados, con el tiempo andando hasta la arena: salen al momento. Conviene actualizarlos un par de veces al año (cómo se hace, en `README.md`).

## Lo que tienes que completar tú
1. **Datos del aviso legal**: en `index.html`, busca «pendiente de completar» y pon titular, NIF, domicilio y correo. En `anunciate.html`, pon el correo de contacto (también pone «pendiente de completar»).
2. **Tiempo (Open-Meteo)**: es gratis mientras la web no tenga ingresos. Cuando pongas anuncios, patrocinios o afiliación, contrata su plan comercial y pega la clave en `const OM_KEY=""` dentro de `index.html`.
   - Ojo con el gasto: cada visita nueva pide el tiempo de las 90 playas de golpe, unas 190 llamadas. Sin clave no importa, porque el límite gratuito (10.000 al día) cuenta por visitante. Con clave cuentan todas las visitas juntas, así que antes de activarla conviene que el tiempo se descargue una vez por hora en un archivo de la propia web y que los visitantes lean ese archivo. Pídelo cuando vayas a dar ese paso.
3. **Cámaras de empresas privadas que se ven dentro de la página**: vídeos de rtsp.me (de Hispacams y Webcams de Asturias) y la cámara de Berria (IPCamLive). Sus dueños permiten insertarlas, pero antes de cobrar pide permiso por escrito o déjalas solo como enlace.
4. **Medir visitas (opcional, sin cookies)**: crea una cuenta gratis en goatcounter.com con un código, por ejemplo `costanorte`, y escríbelo en `const GC=""` dentro de `index.html`. Desde ese momento se cuentan las visitas, las playas más vistas, las rutas abiertas y los clics en anuncios, y el aviso de privacidad lo explica solo.
5. **Alta de autónoma y fiscalidad**: con un gestor, cuando los ingresos sean habituales.

## Si cambias de dirección web
La vista previa y la dirección canónica apuntan a `https://juliavaqueero.github.io/costa-norte/`. Si pasas a un dominio propio (por ejemplo costanorte.es, si está libre), busca `github.io` en `index.html` y `anunciate.html` y cámbialo por el dominio nuevo.

## Siguiente paso
Publicar con dominio propio, activar la medición de visitas y, con los primeros datos, ir a ver a los negocios de las playas más vistas.
