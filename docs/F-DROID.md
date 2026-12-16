# Pulso de Lectura · Preparación para F-Droid

**Estado: borrador de preparación; no listo para enviar.** El repositorio permanece privado. La APK v1 privada conserva su firma y paquete para actualizar la instalación actual; no equivale a una compilación aprobada por F-Droid.

## Antes de enviar al catálogo principal

1. **Fuente y licencias.** Con autorización, publicar el código real (preferiblemente preparar un espejo revisado antes de exponer el historial privado) y etiquetar el commit de la compilación evaluada. Elegir y añadir una licencia libre aprobada por el titular; no aparecieron `LICENSE` ni `COPYING` en la base 0.3.8. Inventariar derechos de la imagen Latido, fuentes DejaVu, textos incluidos, capturas y dependencias; conservar los avisos y licencias de redistribución. Usar libros y datos sintéticos en las capturas. Verificar el requisito de seis meses de desarrollo público o una excepción aplicable (por ejemplo, usuarios demostrados), sin dar por cumplida la elegibilidad.
2. **Compilación limpia y escaneo.** Documentar SDK/JDK/Flutter, Flet 1.1.4, pypdf 7.4.0 y las dependencias transitivas Android/Dart/Python con versión, origen, licencia y huella, empezando por el CPython para Android ARM64 que Serious Python descarga y empaca. La excepción del SDK oficial de Flutter no cubre automáticamente ese runtime. Confirmar la procedencia y reproducibilidad de la plantilla Flet fijada por hash y del runtime; demostrar compilación desde cero sin caché particular, escanear con `fdroid scanner` y compilar con `fdroid build` en entorno limpio. No marcar excepciones de escáner para esconder hallazgos. Que el APK local compile no demuestra aceptación ni reproducibilidad.
3. **Firma y datos.** El APK privado actual y la versión F-Droid podrían tener firmas que Android no permite cruzar. Elegir firma y estrategia de distribución antes de enviar. Probar un flujo local de exportación y restauración de `books.json` (incluye texto extraído, progreso, marcadores y favoritos) y `reader-settings.json` con un EPUB desechable; un export contiene texto de libros y debe tratarse como privado. No pedir que se desinstale la app instalada ni distribuir sus claves. Si se pretende conservar la firma del desarrollador, verificar la vía de F-Droid para compilaciones reproducibles y no asumir que admite migrar desde la clave de prueba.
4. **Ficha y control.** Crear Fastlane en `fastlane/metadata/android/es-MX/`: `title.txt`, `short_description.txt`, `full_description.txt`, `images/icon.png`, `images/phoneScreenshots/1.png` y `changelogs/<versionCode>.txt`. Añadir en-US cuando haya una traducción revisada. Confirmar ID, versión y código leyendo el APK; etiquetar el commit exacto después de autorizar publicación.

## Ficha en español

**Título:** Pulso de Lectura

**Descripción corta:** Lector sin conexión de PDF y EPUB con guía por renglón

**Descripción completa:** Pulso de Lectura abre PDF con texto seleccionable y EPUB de texto ajustable directamente en tu teléfono, sin servidor. Desliza la guía para concentrarte en un renglón a la vez. Ajusta la letra, el tema y la máscara, guarda marcadores y vuelve al punto donde dejaste el libro.

Organiza los libros con Historial y Favoritos. Consulta el tiempo activo y una estimación de tu ritmo de lectura. Pulso no admite OCR para PDF escaneados ni EPUB con DRM o diseño fijo.

**Novedades 1.0.0, si la candidata supera la comparación:** Reorganización interna para facilitar el mantenimiento. Se conservan la guía por renglón, los gestos, los marcadores, los favoritos y el avance de lectura.

## Esqueleto de fdroiddata (no enviar)

Ruta: `metadata/com.mercury.lector_guia_bloque_0.yml`. Campos de demostración, no receta validada; los valores comentados quedan sin publicar hasta su confirmación.

```yaml
# Categories:
#   - Reading
# License: <identificador SPDX aprobado>
# SourceCode: <URL pública autorizada>
# RepoType: git
# Repo: <mismo repositorio público>
Builds:
  - versionName: '1.0.0'
    versionCode: 14  # confirmar contra el manifiesto final
    disable: Falta validar licencia, fuente pública y compilación limpia
    # commit: <tag o SHA de código exacto>
    # build: <receta reproducible sin la firma de prueba>
    # output: <ruta inequívoca al APK producido>
```

Fuentes: [Política de inclusión](https://f-droid.org/docs/Inclusion_Policy/) · [Guía de envío](https://f-droid.org/docs/Submitting_to_F-Droid_Quick_Start_Guide/) · [Ficha y capturas](https://f-droid.org/docs/All_About_Descriptions_Graphics_and_Screenshots/) · [Esquema fdroiddata](https://f-droid.org/docs/Build_Metadata_Reference/) · [Compilaciones reproducibles](https://f-droid.org/docs/Reproducible_Builds/) · [Serious Python](https://github.com/flet-dev/serious-python#how-packaging-works).

## Procedencia de IA y recursos

Pulso no incorpora un modelo de IA ni envía el texto de los libros a un servicio de IA. Se usó asistencia de IA durante el desarrollo y la preparación de esta ficha; el mantenedor debe revisar el código y documentar el origen y los derechos de las imágenes antes de publicar. La política de inclusión no presenta una prohibición general de desarrollo asistido; se aplican los requisitos de licencia, atribución, calidad y compilación. La propuesta [#699](https://gitlab.com/fdroid/admin/-/issues/699) distingue las contribuciones al propio proyecto F-Droid de las apps del catálogo; no usarla como aprobación de una app. Los avisos DejaVu ya se conservan en `src/assets/LICENSE-DejaVu.txt`; falta cerrar el inventario de la aplicación y sus demás recursos.

Las fichas de texto están en `fastlane/metadata/android/es-MX` y `fastlane/metadata/android/en-US`. Aún no se agregan el ícono ni las capturas como materiales de distribución. No se cambió la visibilidad ni se envió una solicitud.

## Evidencia de la compilación privada 1.0.0

- ID `com.mercury.lector_guia_bloque_0`, versión `1.0.0`, código `14`, min SDK 24, ARM64. La firma de prueba se conserva únicamente para actualizar la instalación privada.
- El registro de resolución local identifica Flutter 3.47.9, Flet 1.1.4, Serious Python 6.1.3, Serious Python Android 6.1.4 y CPython 3.14.10. El complemento resuelve el archivo [python-android-dart-3.14.10-arm64-v8a.tar.gz](https://github.com/flet-dev/python-build/releases/download/20261027/python-android-dart-3.14.10-arm64-v8a.tar.gz) del release 20261027. SHA-256 observado en caché de la compilación privada: `526ad2692fc312c65c2be8ebaacff9da358b4503195fd01b3771ce28954a8675`. Esto identifica el insumo; no demuestra que F-Droid lo acepte ni sustituye el rebuild limpio.
- El manifiesto base de Flet incluye `INTERNET` y `ACCESS_NETWORK_STATE`. La lectura de libros no requiere conectividad, pero la presencia de permisos de red exige revisar su origen y verificar el comportamiento en modo avión y el tráfico del binario de distribución antes de declarar una ficha de privacidad definitiva.
- Borrador YAML separado: `docs/fdroid/com.mercury.lector_guia_bloque_0.yml.example`. La validación sintáctica y los tamaños de los textos no sustituyen `fdroid lint`, `fdroid scanner` ni `fdroid build`.

### Perfil local de escaneo (rama de preparación)

El escáner de la APK privada detectó el bloque de firma `0x504B4453` (*Dependency metadata*), que Android Gradle genera para Google Play. El perfil separado `--fdroid-preflight` configura `dependenciesInfo { includeInApk = false; includeInBundle = false }` en la plantilla Android fijada. Es la [opción documentada por Android](https://developer.android.com/build/dependencies#dependency-metadata). No elimina dependencias ni excluye hallazgos del escaneo. La ruta privada original conserva exactamente su plantilla anterior.

Para una prueba local: `bash tools/build_android.sh --fdroid-preflight` con los mismos requisitos del entorno de compilación; luego ejecutar `fdroid scanner --exit-code RUTA_APK`. Conservar la salida como artefacto de prueba, no de distribución. Ese escaneo no reemplaza la validación de la fuente, la compilación limpia, la licencia ni una firma de publicación.
