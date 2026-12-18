# Pulso de Lectura · Preparación para F-Droid

**Estado: borrador de preparación; no listo para enviar.** El repositorio es público. [La versión 1.2.2 de GitHub](https://github.com/mercurysama/pulso-de-lectura/releases/tag/v1.2.2) es la referencia de distribución, no una compilación aprobada por F-Droid.

## Antes de enviar al catálogo principal

1. **Fuente y licencias.** El código de referencia está publicado y etiquetado como `v1.2.2`. El código propio usa [Apache-2.0](../LICENSE); esta licencia no sustituye los permisos ni los avisos de los recursos externos. Inventariar derechos de la imagen Latido, fuentes DejaVu, textos incluidos, capturas y dependencias; conservar los avisos y licencias de redistribución. Usar libros y datos sintéticos en las capturas. Documentar seis meses de desarrollo público activo o una excepción aplicable (por ejemplo, usuarios demostrados). La primera constatación de visibilidad pública es del 16 de diciembre de 2026; junio de 2027 es una referencia si sigue el desarrollo activo, no una fecha de admisión.
2. **Compilación limpia y escaneo.** Documentar SDK/JDK/Flutter, Flet 1.1.4, pypdf 7.4.0 y las dependencias transitivas Android/Dart/Python con versión, origen, licencia y huella, empezando por el CPython para Android ARM64 que Serious Python descarga y empaca. La excepción del SDK oficial de Flutter no cubre automáticamente ese runtime. Confirmar la procedencia y reproducibilidad de la plantilla Flet fijada por hash y del runtime; demostrar compilación desde cero sin caché particular, escanear con `fdroid scanner` y compilar con `fdroid build` en entorno limpio. No marcar excepciones de escáner para esconder hallazgos. Que el APK local compile no demuestra aceptación ni reproducibilidad.
3. **Firma y datos.** La APK de GitHub y una versión firmada por F-Droid no se actualizan entre sí con certificados distintos. La opción preferida para conservar actualizaciones sobre GitHub es demostrar una compilación reproducible y evaluar la publicación con la misma firma del desarrollador. Elegir firma y estrategia de distribución antes de enviar. Probar un flujo local de exportación y restauración de `books.json` (incluye texto extraído, progreso, marcadores y favoritos) y `reader-settings.json` con un EPUB desechable; un export contiene texto de libros y debe tratarse como privado. No pedir que se desinstale la app instalada ni distribuir sus claves. Si se pretende conservar la firma del desarrollador, verificar la vía de F-Droid para compilaciones reproducibles y no asumir que admite migrar desde la clave de prueba.
4. **Ficha y control.** Completar el Fastlane existente en `fastlane/metadata/android/es-MX/`: `title.txt`, `short_description.txt`, `full_description.txt`, `images/icon.png`, `images/phoneScreenshots/1.png` y `changelogs/<versionCode>.txt`. Revisar también el texto ya presente en `en-US`. Usar dos capturas del lector en modo normal: guía por renglón y Biblioteca, sin datos personales. Agregar ficha y capturas al siguiente candidato, sin mover la etiqueta `v1.2.2`. Confirmar ID, versión y código leyendo el APK; etiquetar el commit exacto después de autorizar publicación.

## Ficha en español

**Título:** Pulso de Lectura

**Descripción corta:** Lector sin conexión de PDF y EPUB con guía por renglón

**Descripción completa:** Pulso de Lectura abre PDF con texto seleccionable y EPUB de texto ajustable directamente en tu teléfono, sin servidor. Desliza la guía para concentrarte en un renglón a la vez. Ajusta la letra, el tema y la máscara, guarda marcadores y vuelve al punto donde dejaste el libro.

Organiza los libros con Historial y Favoritos. Consulta el tiempo activo y una estimación de tu ritmo de lectura. Pulso no admite OCR para PDF escaneados ni EPUB con DRM o diseño fijo.

**Referencia 1.2.2:** ID `com.mercury.lector_guia_bloque_0`, código `19`, Android 7+ y ARM64. La firma de GitHub se verificó; no se verificó una compilación de F-Droid.

## Esqueleto de fdroiddata (no enviar)

Consultar el [YAML de referencia deshabilitado](fdroid/com.mercury.lector_guia_bloque_0.yml.example). Falta validar la receta; no ejecutar ni enviar este borrador como propuesta lista.

Fuentes: [Política de inclusión](https://f-droid.org/docs/Inclusion_Policy/) · [Guía de envío](https://f-droid.org/docs/Submitting_to_F-Droid_Quick_Start_Guide/) · [Ficha y capturas](https://f-droid.org/docs/All_About_Descriptions_Graphics_and_Screenshots/) · [Esquema fdroiddata](https://f-droid.org/docs/Build_Metadata_Reference/) · [Compilaciones reproducibles](https://f-droid.org/docs/Reproducible_Builds/) · [Serious Python](https://github.com/flet-dev/serious-python#how-packaging-works).

## Procedencia de IA y recursos

Pulso no incorpora un modelo de IA ni envía el texto de los libros a un servicio de IA. Se usó asistencia de IA durante el desarrollo y la preparación de esta ficha; el mantenedor debe revisar el código y documentar el origen y los derechos de las imágenes antes de publicar. La política de inclusión no presenta una prohibición general de desarrollo asistido; se aplican los requisitos de licencia, atribución, calidad y compilación. La propuesta [#699](https://gitlab.com/fdroid/admin/-/issues/699) distingue las contribuciones al propio proyecto F-Droid de las apps del catálogo; no usarla como aprobación de una app. Los avisos DejaVu ya se conservan en `src/assets/LICENSE-DejaVu.txt`; falta cerrar el inventario de la aplicación y sus demás recursos.

Las fichas de texto están en `fastlane/metadata/android/es-MX` y `fastlane/metadata/android/en-US`. Aún no se agregan el ícono ni las capturas como materiales de distribución. No se cambió la visibilidad ni se envió una solicitud.

## Evidencia de la compilación privada 1.0.0

- ID `com.mercury.lector_guia_bloque_0`, versión `1.0.0`, código `14`, min SDK 24, ARM64. Este registro es histórico; no debe confundirse con el APK público firmado ni con una prueba del candidato 1.2.2.
- El registro de resolución local identifica Flutter 3.47.9, Flet 1.1.4, Serious Python 6.1.3, Serious Python Android 6.1.4 y CPython 3.14.10. El complemento resuelve el archivo [python-android-dart-3.14.10-arm64-v8a.tar.gz](https://github.com/flet-dev/python-build/releases/download/20261027/python-android-dart-3.14.10-arm64-v8a.tar.gz) del release 20261027. SHA-256 observado en caché de la compilación privada: `526ad2692fc312c65c2be8ebaacff9da358b4503195fd01b3771ce28954a8675`. Contrastar esta entrada histórica con el [código de construcción de los runtimes](https://github.com/flet-dev/python-build) y con las dependencias efectivas de la futura compilación. Esto identifica el insumo; no demuestra que F-Droid lo acepte ni sustituye el rebuild limpio.
- El manifiesto base de Flet incluye `INTERNET` y `ACCESS_NETWORK_STATE`. La lectura de libros no requiere conectividad, pero la presencia de permisos de red exige revisar su origen y verificar el comportamiento en modo avión y el tráfico del binario de distribución antes de declarar una ficha de privacidad definitiva.
- Borrador YAML separado: `docs/fdroid/com.mercury.lector_guia_bloque_0.yml.example`. La validación sintáctica y los tamaños de los textos no sustituyen `fdroid lint`, `fdroid scanner` ni `fdroid build`.
