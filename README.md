# Costa Norte

Webcams en directo y tiempo de las playas del norte de España, de Galicia a Euskadi.

Es una página estática que se publica con GitHub Pages desde la rama `main`:

- `index.html`: la web entera (mapa, cámaras, tiempo, parte de surf, cómo llegar y aviso legal).
- `playa-tipo.jpg`: la foto de la playa tipo sobre la que se dibuja la simulación del mar.
- `anunciate.html`: la página para anunciantes.
- `og.jpg`: la imagen que sale al compartir el enlace.
- `aparcamientos.js`: los aparcamientos de cada playa, ya calculados (ver «Aparcamientos»).
- `herramientas/`: la herramienta que calcula `aparcamientos.js`, la lista de playas que usa y el informe de la última vez que se pasó.

Fuentes de datos:

- Tiempo y olas: Open-Meteo (CC BY 4.0).
- Búsqueda de pueblos en «Salgo desde»: geocodificador de Open-Meteo con datos de GeoNames (CC BY 4.0). Con la clave comercial de Open-Meteo se usa también para esto.
- Mapa, fotos aéreas y posición de las playas: © Instituto Geográfico Nacional, PNOA y Nomenclátor Geográfico Básico (CC BY 4.0, scne.es).
- Aparcamientos: © colaboradores de OpenStreetMap (ODbL).
- Cada cámara pertenece a su titular y enlaza a su web.

## Aparcamientos

Los aparcamientos se sacan de OpenStreetMap una sola vez y se guardan en `aparcamientos.js`, en vez de pedirlos cada vez que alguien abre una playa. Así salen al momento y no dependen de los servidores públicos de OpenStreetMap, que a menudo van saturados.

Para cada playa se mide el camino andando desde cada aparcamiento hasta la arena por calles y senderos, no en línea recta, así que no sale uno que está al otro lado de una ría. Se quitan los privados, los de clientes de un negocio, los de autobuses y los de dentro de los campings, y se dejan los cinco mejores.

Si una playa no está en el archivo (por ejemplo, una que añadas después), la página los pide en ese momento a OpenStreetMap. Si no contesta en unos segundos, ofrece buscarlos en Google Maps o, en el iPhone, en Mapas.

Para actualizarlos (un par de veces al año basta, por ejemplo en primavera, antes del verano):

1. Descarga los extractos de Galicia, Asturias, Cantabria y Euskadi (`galicia-latest.osm.pbf`, etc.) de https://download.openstreetmap.fr/extracts/europe/spain/.
2. Instala `osmium-tool` y los paquetes de Python `osmium` y `shapely`.
3. Desde la carpeta del proyecto, ejecuta:

   ```
   python3 herramientas/aparcamientos.py herramientas/playas.json aparcamientos.js galicia-latest.osm.pbf asturias-latest.osm.pbf cantabria-latest.osm.pbf euskadi-latest.osm.pbf 2> herramientas/aparcamientos.txt
   ```

4. Revisa `herramientas/aparcamientos.txt`, que dice qué ha salido en cada playa, y sube los cambios.

Si añades una playa a la web, añádela también a `herramientas/playas.json`. Si en una playa falta un aparcamiento, lo mejor es añadirlo en openstreetmap.org: aparecerá la próxima vez que se pase la herramienta.

Pendiente antes de tener ingresos: ver `LANZAMIENTO.md`.
