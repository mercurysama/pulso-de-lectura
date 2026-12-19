# Pulso de Lectura · Prueba B (22)

Esta compilación de depuración no cambia v1.2.2 estable ni envía nada a F-Droid.

- **Texto:** los paneles Texto y Máscara comparten la primera pestaña. En Android la orientación empieza en Vertical; Horizontal pide girar el lector al sistema y conserva el ancla en el texto. El sistema puede ignorar esta preferencia en algunas pantallas grandes.
- **Gestos:** tres dedos simultáneos vuelven a Mis libros en el lector normal de Android. Tres toques consecutivos con un dedo siguen guardando un marcador. No hay pellizco ni atajos dibujados.
- **Resumen al salir:** en Inicio, desactivado de fábrica. Mide la sesión del libro actual con renglones validados, sin sumar descansos ni pantallas saltadas.
- **Logros:** meta por palabras, medallas y vitrina local. Una vista previa permite compartir por el menú del dispositivo y quitar el título del libro. No cambia el ícono del lanzador.
- **Pomodoro:** al terminar la fase en el lector normal se solicita el aviso en ese momento, sin esperar a reabrir la app. Android confirma si inició vibración o sonido; si no confirma vibración, Pulso intenta la alternativa de primer plano. El timbre opcional respeta el volumen de alarmas. El aviso en pantalla bloqueada queda sujeto a Android.

## Prueba en teléfono

1. En el lector normal, ajusta lectura y descanso a un minuto. Activa el timbre, sube el volumen de alarmas y no salgas al terminar. Comprueba aviso y espera del tomate. Tócalo y repite al terminar el descanso. Más tarde repite bloqueando el teléfono.
2. Activa Horizontal y vuelve a Vertical a mitad de un libro. Comprueba que el renglón sigue visible.
3. Prueba tres dedos simultáneos y tres toques separados. Activa el resumen; avanza leyendo una pantalla, salta otra y comprueba el resultado al pulsar Salir.
4. Lee renglones desde la guía. Comprueba que saltar no suma palabras al reto y que pulsar Compartir ofrece una vista previa antes de abrir el menú del dispositivo.

Si activaste Pomodoro antes de preparar Cacomixtle, su lector bloqueado muestra el tomate en la franja inferior. Tócalo para pausar, reanudar o confirmar la siguiente fase. Al desbloquear, Pulso recupera el estado del mismo temporizador. Los ajustes siguen detrás del bloqueo.
