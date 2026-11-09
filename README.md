# Warehouse-Web-App

## Acceso a carpetas locales

Las páginas **Crear estructura** y **Editar estructuras** acceden a una carpeta
del ordenador mediante el navegador. Usa Chrome o Edge en HTTPS o en localhost,
y permite el acceso de lectura y escritura cuando el navegador lo solicite.
La funcionalidad se ha probado con Streamlit 1.66.1.

1. Pulsa **Seleccionar carpeta principal** y elige la carpeta donde estarán los
   centros. El navegador no comparte su ruta completa con el servidor.
2. Selecciona o introduce un centro y un área. Al generar una estructura se
   crean automáticamente las carpetas necesarias y se guardan el Excel y su
   JSON de parámetros. Si el navegador vuelve a solicitar permiso, concédelo
   usando el botón que aparece en la aplicación.
3. En **Editar estructuras**, selecciona el archivo y se cargará automáticamente.
   Si el navegador solicita de nuevo permiso, concédelo con el botón indicado.
   Las nuevas versiones se guardan automáticamente. Para eliminar una estructura,
   activa el selector de confirmación y pulsa **ELIMINAR ESTRUCTURA**; si el
   permiso ha caducado, el navegador puede solicitarlo nuevamente.
4. Si el contenido de la carpeta cambia fuera de la aplicación, pulsa
   **Actualizar carpeta**. Tras recargar la página o perder el permiso, vuelve
   a seleccionar la carpeta.

Los archivos que se cargan para editar, y los archivos generados, pasan por el
servidor de Streamlit. El acceso a la carpeta sigue estando controlado por el
navegador; la aplicación no puede escribir en ella sin la selección y permisos
del usuario.