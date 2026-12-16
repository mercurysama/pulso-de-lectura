# Pulso de Lectura

Lector para Android en Python y Flet. Procesa PDF y EPUB en el teléfono sin servidor. Una franja descubre el renglón de lectura mientras el resto del texto queda detrás de una máscara negra.

## v1.0.0 · Actualización privada

1. Instala encima de la APK anterior, sin desinstalar, para conservar datos. Abre **Mis libros → +** y selecciona un PDF de texto o un EPUB refluible sin DRM. También puedes usar **Abrir con → Pulso de Lectura** en el explorador.
2. Cierra y vuelve a abrir la app: aparece Latido al cargar y, por defecto, Pulso retoma el último libro en el renglón guardado. Un archivo abierto desde el explorador tiene prioridad. Vuelve a **Mis libros** desde el menú de lectura. En la pestaña **Historial**, lo último que abriste queda arriba. El panel se mantiene fijo y los libros se desplazan dentro; el botón + queda fuera. Un toque en el título muestra el nombre completo y las estadísticas; dos toques abren el libro. La estrella a la derecha añade o quita el libro de **Favoritos** y conserva tu selección al reiniciar. En ambas pestañas los títulos largos se acortan en la lista. La versión anterior no guardaba fechas de apertura: los libros antiguos quedan en orden inverso de importación hasta que se reabran.
3. En el lector, un doble toque abre **Ajustes de lectura**:
   - **Máscara**: autoenfoque, color de la guía, franja inferior y opacidad.
   - **Marcadores**: tres toques rápidos sobre el área del texto guardan el renglón visible. Desde esta pestaña puedes volver a cualquier marcador, incluso si se redistribuyó el texto.
   - **Temas**: oscuro, claro, noche cálida, cian o azul. El tema solo cambia el área de lectura; la máscara y la franja inferior siguen negras.
   - **Texto**: tamaño, tipografía mono, sans o serif, y margen lateral.
   - **Inicio**: desactiva **Reabrir el último libro** para arrancar en **Mis libros**. También puedes llegar a este ajuste desde el engrane del catálogo.
   - La barra **Posición** sirve para saltar a cualquier pantalla del libro. Las pestañas van en su panel; los botones **Seguir leyendo**, **Mis libros** y **Salir** quedan aparte, en ese orden. Salir guarda la posición.
4. Cambia franja y opacidad, vuelve a leer, cierra la app y ábrela otra vez. Los valores se guardan localmente. La app intenta conservar el punto de lectura cuando cambia el ancho o la tipografía.
5. La app oculta las barras de Android; desliza desde un borde para mostrarlas temporalmente. Un arrastre que nace en la franja de control inferior no cambia el renglón ni la página. Dentro de la franja negra inferior del lector se ven la hora local, el tiempo de la sesión y el número de pantalla dentro del libro.
6. Desliza la guía: al cambiar de renglón hay un toque háptico ligero; el de cambio de página es más marcado. En una pantalla intermedia, al arrastrar dentro de la franja inferior se emite un toque háptico corto, una vez por gesto, si el dispositivo y sus ajustes lo permiten. La página cambia solo al soltar en la franja.
7. Recorre el último renglón y suelta. Dos toques hápticos, distintos del toque único de cambio de página, acompañan **Fin del texto**. El panel muestra las páginas originales del PDF o las secciones del EPUB, las palabras, el ritmo estimado y el tiempo activo. Usa la barra de posición para volver a leer; los libros de una sola pantalla muestran **Releer**.

Los documentos abiertos desde el explorador se copian a una bandeja privada temporal, se procesan y se eliminan de esa bandeja. Se conserva el texto extraído, no una copia permanente del original. Si un PDF anterior no muestra cuántas páginas tiene, reimporta el mismo archivo para completar el dato sin perder el avance.

### Alcance

Esta prueba lee texto, no reproduce la maquetación original ni imágenes. EPUB: texto ajustable, sin DRM ni diseño fijo, en el [orden de lectura del EPUB](https://www.w3.org/TR/epub-33/#sec-spine-elem). PDF: texto seleccionable, sin contraseña ni OCR, hasta 500 páginas; encabezados, pies y columnas complejas pueden requerir revisión. El selector admite archivos de hasta 35 MB. El tiempo activo y el ritmo estimado son métricas de la guía, no mediciones exactas, y pueden cambiar si se redistribuye el texto. La apertura externa de PDF se verificó en la v0.2.1 en un Android físico; En Android se verificaron EPUB, preferencias, reapertura, pantalla de arranque y el toque de cambio de página. La franja informativa se vio en Android; la intensidad de renglón se reajustó porque no se percibía. La salida, los gestos y la intensidad nueva deben comprobarse en el teléfono para esta versión.

La v1.0.0 reorganiza la importación, la lógica de toques y tiempo de sesión, y la vista del lector. Conserva el comportamiento y los datos de la base estable 0.3.8. El Pomodoro y el nuevo resumen flotante quedan para una iteración posterior. La [preparación para F-Droid](docs/F-DROID.md) es un borrador; la app aún no se ha enviado al catálogo.

## Compilar y ejecutar pruebas

Python 3.12 o posterior y las versiones fijadas en `pyproject.toml`. Para compilar Android hacen falta el SDK de Android, JDK y el SDK de Flutter compatible con Flet.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install 'flet[all]==1.1.4' 'pypdf==7.4.0'
PYTHONPATH=src python -m unittest discover -s tests -v
bash tools/build_android.sh
```

El script aplica el registro para PDF y EPUB a la plantilla oficial Flet verificada. La compilación local usa una firma de prueba: para actualizar una instalación existente sin desinstalarla, debe coincidir. Actualiza el repositorio privado con el código exacto de cada compilación entregada. No subas la APK ni las claves de firma al repositorio.

## Apoyar el proyecto

[Donar por PayPal](https://paypal.me/mercurysama)

## Licencia

El código original de Pulso de Lectura se distribuye bajo la [licencia Apache 2.0](LICENSE) (`Apache-2.0`). Las dependencias y las tipografías conservan sus propias licencias; consulta el [aviso de DejaVu](src/assets/LICENSE-DejaVu.txt). Esta licencia del código no se aplica automáticamente al ícono Latido, las ilustraciones ni a otros recursos visuales; su redistribución debe revisarse por separado.
