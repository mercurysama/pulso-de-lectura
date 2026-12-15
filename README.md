# Pulso de Lectura · Bloque 0

Prototipo aislado en Python y Flet. Solo incluye texto ficticio. No importa libros, no pide acceso al almacenamiento compartido y no modifica ningún repositorio.

## Prueba en Android

1. Abrir la APK de prueba. Debe aparecer la primera línea, con el resto oculto, y el punto de inicio debajo.
2. Tocar a la derecha para avanzar y a la izquierda para retroceder. En la primera/última pantalla no debe ir más allá.
3. Dar doble toque en el mismo lado. Debe abrirse el menú sin que cambie el número de pantalla.
4. Volver al texto, apoyar el dedo y arrastrar hacia abajo y hacia arriba. Debe aparecer la franja encima del dedo, sin cambios de página. El último renglón se lee completo. Luego hay un margen negro, sin texto. Solo al soltar en ese margen se pasa a la siguiente pantalla y se vuelve a mostrar el punto. Si regresas del margen antes de soltar, conservas la pantalla. La última pantalla no se repite. En el menú se ajustan el color del punto y la altura del margen de control. El cambio de altura recalcula cuántas líneas caben.
5. Repetir en modo Libre (desactivar Autoenfoque en el menú). La franja debe seguir al dedo sin ajustarse a la altura de la línea.
6. Girar el teléfono y repetir. La posición aproximada del texto en este prototipo no es el marcador persistente del lector final.
7. Repetir en modo avión. La prueba no necesita un servidor remoto.

La prueba debe hacerse en Android real antes de dar por listo el bloque. Si un doble toque cambia de página o un arrastre corta un renglón, anotar orientación, zona y gesto.

## Compilación reproducible

Python 3.12 para desarrollo y Flet 1.1.4 (fijado en pyproject.toml). La herramienta de esta versión descarga o reutiliza el Flutter SDK compatible (3.47.9). Para Android también hacen falta un JDK compatible (Flet eligió JDK 17 en esta prueba), Android SDK y acceso a las fuentes de dependencias de Flet/Flutter/Gradle. Compilación de prueba para ARM64, sin publicar.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install 'flet[all]==1.1.4'
PYTHONPATH=src python -m unittest discover -s tests -v
flet build apk --yes --arch arm64-v8a
```

La compilación de prueba usa archivos ficticios y no requiere claves de producción. Las pruebas de Python cubren geometría, paginación y enlace de callbacks; no sustituyen el reconocimiento táctil del sistema operativo.

## Próxima prueba

La versión 0.1.3 tiene una máscara opaca. Para la siguiente prueba está acordada una máscara negra al 90 % por defecto, con 95 % para comparar. El tema se aplica solo a la zona de texto; el margen inferior sigue siendo negro opaco.
