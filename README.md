# Pulso de Lectura

Lector de prueba para Android en Python y Flet, con máscara negra y punto guía. Funciona sin servidor y procesa el texto de los PDFs en el dispositivo.

## Probar v0.2.1

1. Abre **Mis libros → +** y elige un PDF local con texto seleccionable. También puedes usar **Abrir texto de prueba**.
2. Arrastra el punto para descubrir un renglón a la vez. Toca a la izquierda o derecha para cambiar de pantalla, o suelta en la franja inferior para avanzar. El doble toque abre el menú.
3. En el último renglón, suelta el dedo para ver **Fin del texto**, las páginas originales, palabras del documento, ritmo estimado, tiempo activo y palabras medidas (por separado). **Volver a mis libros** regresa al catálogo.
4. Desde el explorador, elige un PDF → **Abrir con → Pulso de Lectura**. Pruébalo con la app cerrada y también si ya estaba abierta.
5. Un toque en el título muestra sus datos; dos toques vuelven a abrirlo cerca de la última pantalla guardada. Verifica también que el PDF se pueda abrir en modo avión.

La app guarda localmente el texto extraído y los datos básicos de lectura, no una copia permanente del PDF original. Si un PDF de v0.2.0 no muestra el número de páginas, ábrelo otra vez desde su archivo original: se completa ese dato sin borrar su avance. Los documentos que llegan desde el explorador se copian temporalmente al espacio privado de la app y se eliminan de esa bandeja en cuanto se procesan. Las estadísticas se estiman a partir de los renglones que muestra la guía: no todo el tiempo con la app abierta cuenta, y los toques para cambiar de pantalla no suman palabras. La posición y la estimación son aproximadas cuando cambia el tamaño de pantalla.

Límites de esta prueba: hasta 35 MB y 500 páginas; sin OCR, EPUB ni PDFs con contraseña. El orden de lectura y la eliminación de encabezados o pies son aproximados en documentos con formato complejo. La importación desde el catálogo y el cierre de v0.2.0 se probaron en Android físico; la opción «Abrir con» de v0.2.1 se debe comprobar en el explorador del teléfono.

## Compilar y ejecutar pruebas

Usa Python 3.12 o posterior y las versiones fijadas en `pyproject.toml`. Para construir la APK también necesitas el SDK de Android, JDK y el SDK de Flutter compatible con Flet.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install 'flet[all]==1.1.4' 'pypdf==7.4.0'
PYTHONPATH=src python -m unittest discover -s tests -v
bash tools/build_android.sh
```

El ícono Latido está en `src/assets/icon_android.png`. La compilación local usa una firma de prueba; para actualizar una instalación existente sin desinstalarla, debe coincidir la firma.

El script aplica la incorporación de PDF al manifiesto de Android y a MainActivity sobre la plantilla oficial Flet verificada. Al terminar cada compilación de prueba, actualiza el repositorio privado con el código exacto correspondiente a esa APK. No subas el binario ni la clave de firma al repositorio.
