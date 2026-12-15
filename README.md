# Pulso de Lectura

Lector de prueba para Android en Python y Flet, con máscara negra y punto guía. Funciona sin servidor y procesa el texto de los PDFs en el dispositivo.

## Probar v0.2.0

1. Abre **Mis libros → Abrir PDF** y elige un PDF local con texto seleccionable. También puedes usar **Abrir texto de prueba**.
2. Arrastra el punto para descubrir un renglón a la vez. Toca a la izquierda o derecha para cambiar de pantalla, o suelta en la franja inferior para avanzar. El doble toque abre el menú.
3. En el último renglón, suelta el dedo para ver **Fin del texto**, el tiempo activo y las palabras por minuto estimadas. **Volver a mis libros** regresa al catálogo.
4. Un toque en el título muestra sus datos; dos toques vuelven a abrirlo cerca de la última pantalla guardada. Verifica también que el PDF se pueda abrir en modo avión.

La app guarda localmente el texto extraído y los datos básicos de lectura, no una copia del PDF original. Las estadísticas se estiman a partir de los renglones que muestra la guía: no todo el tiempo con la app abierta cuenta, y los toques para cambiar de pantalla no suman palabras. La posición y la estimación son aproximadas cuando cambia el tamaño de pantalla.

Límites de esta prueba: hasta 35 MB y 500 páginas; sin OCR, EPUB ni PDFs con contraseña. El orden de lectura y la eliminación de encabezados o pies son aproximados en documentos con formato complejo. PDF y catálogo todavía requieren validación en Android físico.

## Compilar y ejecutar pruebas

Usa Python 3.12 o posterior y las versiones fijadas en `pyproject.toml`. Para construir la APK también necesitas el SDK de Android, JDK y el SDK de Flutter compatible con Flet.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install 'flet[all]==1.1.4' 'pypdf==7.4.0'
PYTHONPATH=src python -m unittest discover -s tests -v
flet build apk --yes --arch arm64-v8a --build-number 3 --bundle-id com.mercury.lector_guia_bloque_0
```

El ícono Latido está en `src/assets/icon_android.png`. La compilación local usa una firma de prueba; para actualizar una instalación existente sin desinstalarla, debe coincidir la firma.
