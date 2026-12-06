# Guía para los incisos i), j) y k)

## k) Subir el proyecto a GitHub

El proyecto ya trae un repositorio Git local con el primer commit hecho y un `.gitignore`.
Solo falta conectarlo con tu cuenta.

### Paso 1. Crear el repositorio vacío en GitHub (portal)
1. Entra a <https://github.com/new>.
2. **Repository name:** `reproductor-musica-proyecto-integrador` (o el que prefieras).
3. Visibilidad: **Public** (o Private y agrega a tu docente como colaborador en *Settings → Collaborators*).
4. **No** marques "Add a README", ".gitignore" ni "license": el proyecto ya los trae.
5. Clic en **Create repository** y copia la URL HTTPS que aparece.

✅ *Punto de control:* ves una página que dice "…or push an existing repository from the command line".

### Paso 2. Conectar y subir (terminal, dentro de la carpeta `proyecto_integrador`)
```bash
git config user.name  "Tu Nombre"            # solo la primera vez
git config user.email "tu_correo@ejemplo.com"
git remote add origin https://github.com/TU_USUARIO/reproductor-musica-proyecto-integrador.git
git branch -M main
git push -u origin main
```
GitHub pedirá autenticarse. Con HTTPS ya no se acepta la contraseña de la cuenta: usa el inicio de
sesión en el navegador que abre Git Credential Manager, o un *Personal Access Token*
(GitHub → Settings → Developer settings → Personal access tokens).

✅ *Punto de control:* al recargar la página del repositorio aparecen las carpetas `src/`, `notebooks/`, `data/`…

### Paso 3. Cambios posteriores
```bash
git add .
git commit -m "Describe el cambio"
git push
```

> Alternativa sin terminal: **GitHub Desktop** → *File → Add local repository* → elegir la carpeta →
> *Publish repository*.

Para el reporte: copia la URL del repositorio (p. ej. `https://github.com/TU_USUARIO/reproductor-musica-proyecto-integrador`)
y pega el código de `src/reproductor/gui.py` (el reproductor) como anexo de código fuente.

---

## i) Guion sugerido para el video (máximo 5 minutos)

Grabación de pantalla: en Windows, **Win + Alt + R** (Xbox Game Bar) o la Herramienta Recortes
(modo video); en macOS, **Cmd + Shift + 5**; o bien OBS Studio. Antes de grabar, abre el reproductor
con `python main.py` y el editor con `gui.py`.

| Tiempo | Qué mostrar | Qué decir (idea) |
|---|---|---|
| 0:00 – 0:20 | Portada / tu nombre y la ventana del reproductor | Presentación: reproductor en Python con tkinter, pygame.mixer y os |
| 0:20 – 1:00 | `gui.py`: bloque de importaciones y clase `MotorAudio` | a) y b): para qué sirve cada biblioteca; lógica separada de la interfaz |
| 1:00 – 1:30 | Botón **Abrir carpeta…** → elegir `musica_demo` | e): `filedialog.askdirectory` + `os.listdir` filtrando .mp3/.wav/.ogg |
| 1:30 – 2:30 | Doble clic en una canción, ▶, ⏸, ▶ (continúa), ⏹ | c) y d): reproducir, pausar/continuar, detener; el título cambia en el panel |
| 2:30 – 3:10 | ⏭ y ⏮; ⏩ y ⏪ (±10 s); arrastrar la barra de progreso | c): siguiente/anterior y avanzar/devolver dentro de la canción |
| 3:10 – 3:40 | Deslizar el volumen; mostrar 00:05 / 00:16 avanzando | g) y h): control de volumen y tiempo transcurrido / duración total |
| 3:40 – 4:20 | Dejar terminar una canción (pasa sola a la siguiente); panel de historial; filtro | Avance automático, historial con pila (Etapa 1), filtro de la lista |
| 4:20 – 4:50 | Archivo con nombre de una canción del catálogo → panel "Similares (KNN)" | Conexión con la sección 2.1: KNN recomienda canciones parecidas |
| 4:50 – 5:00 | Repositorio en GitHub | Cierre e invitación a revisar el código |

Consejo para el paso 4:20: copia cualquier pista de `musica_demo` y renómbrala, por ejemplo,
`Juicy.ogg` o `Penny Lane.wav`; el reproductor la reconoce en el catálogo y muestra sus datos.

## j) Compartir el video
* **YouTube:** subir como *No listado* (cualquiera con el enlace puede verlo) o *Privado* compartiendo
  con el correo de tu docente.
* **OneDrive / Google Drive / Dropbox:** subir el archivo → *Compartir* → "Cualquier persona con el enlace
  puede ver". Abre el enlace en una ventana de incógnito para comprobar que funciona.
* Pega el enlace en el reporte (inciso j).
