# Manual del día del despliegue del demo en un VPS

Este manual sirve para seguirlo sin ayuda. Cada bloque de comandos indica dónde se ejecuta:

- **[LAPTOP]**: el equipo Windows del proyecto (PowerShell o Git Bash, según se indique).
- **[SERVIDOR]**: el VPS, por SSH.

> **Importante.** El demo en la nube es un **apoyo temporal**. **El plan principal de la sustentación sigue siendo la ejecución local** en la laptop. **En el servidor NO corren el rastreo de SIAU ni los correos programados**: «Iniciar rastreo» está desactivado y los avisos por correo también. Solo funciona el correo de recuperación de contraseña, si se configura Gmail.

Referencias:
- Servicios y variables: [despliegue con Docker](despliegue-docker.md).
- Copia de datos: [copia filtrada](copia-filtrada-demo.md).

Convenciones:
- `<IP>` es la IP pública del servidor.
- `<DOMINIO>` es el nombre con el que se accede, por ejemplo `demo.midominio.ec` o `203-0-113-10.sslip.io`.
- `<fecha>` es el sello del volcado, por ejemplo `20261201T150000Z`.

---

## 1. Qué preparar antes

### Qué tener listo antes de empezar

- [ ] **Llave SSH pública** `becanexo_demo.pub`, creada con el punto 2 de esta sección. La privada (`becanexo_demo`) **nunca sale de la laptop**.
- [ ] **Nombre del sitio:** `<IP-con-guiones>.sslip.io` o un subdominio propio (punto 3).
- [ ] **Tres contraseñas nuevas**, distintas de las locales, para el postulante, el administrador principal y el administrador adicional, guardadas en tu gestor de contraseñas. Se teclean en la sección 9.
- [ ] **Una contraseña para el usuario `becanexo` del servidor**, que se pide para usar `sudo`. Se teclea en la sección 3.
- [ ] **Opcional:** una contraseña de aplicación de Gmail nueva, solo para el demo (sección 6).
- [ ] **Regla:** nunca pegues secretos (contraseñas, claves, tokens) en un chat ni en Claude Code. Se escriben solo en el servidor, cuando se piden, o en tu gestor de contraseñas.

### Detalle

1. **Cuenta en el proveedor de VPS.** La tarjeta se registra y se paga **directamente en la web del proveedor**. Sus datos nunca se pegan en un chat, un correo ni un archivo.
2. **Par de claves SSH, creado por ti.** Se crea una sola vez:

   **[LAPTOP]** PowerShell:
   ```powershell
   ssh-keygen -t ed25519 -C "becanexo-demo" -f $HOME\.ssh\becanexo_demo
   ```
   - Ponle una frase de paso.
   - La parte **pública** (`becanexo_demo.pub`) es la que se sube al panel del proveedor al crear el servidor.
   - La privada no sale nunca de la laptop.
3. **Un nombre para el sitio.** Hay dos opciones:
   - **Dominio o subdominio propio:** creas un registro DNS de tipo **A** que apunte a `<IP>`.
   - **Sin comprar dominio: `sslip.io`.** El nombre `<IP-con-guiones>.sslip.io` resuelve solo a esa IP; por ejemplo, `203-0-113-10.sslip.io` → `203.0.113.10`. No hay nada que registrar, y Caddy obtiene el certificado HTTPS automáticamente. Es un dominio compartido por muchas personas: si alguna vez se alcanzan los límites de emisión de Let's Encrypt, Caddy reintenta con otro emisor (ZeroSSL). Si aun así falla, usa un subdominio propio.

   Las variables que dependen del nombre (sección 6) son las mismas en ambos casos:

   | Variable | Valor |
   |---|---|
   | `BECANEXO_SITE_ADDRESS` | `<DOMINIO>` |
   | `DJANGO_ALLOWED_HOSTS` | `<DOMINIO>` |
   | `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<DOMINIO>` |
   | `BECANEXO_PUBLIC_BASE_URL` | `https://<DOMINIO>` |

4. **La copia filtrada de los datos** (sección 8), generada en la laptop el mismo día o el día anterior.

## 2. Servidor recomendado

- **Linux x86-64 con AVX2.** El modelo de IA local lo exige; en ARM no funciona.
- **2 vCPU y 4 GB de RAM**, con unos 25 GB de disco.
- **Ubuntu Server LTS**, por ejemplo 24.04.
- Los **precios se verifican en la web del proveedor en el momento de la compra**: no se dan aquí como fijos. El presupuesto máximo es de 30 dólares en total.

Antes de seguir, comprueba AVX2 en cuanto tengas acceso:

**[SERVIDOR]**
```sh
grep -o -m1 avx2 /proc/cpuinfo || echo "SIN AVX2: este servidor no sirve; elige otro plan o tipo de CPU"
nproc; free -h; df -h /
```

### Notas para Vultr

- **Imagen:** Ubuntu 24.04 LTS x64 **normal**, sin Docker preinstalado ni otras aplicaciones del marketplace. Así la sección 4 se sigue tal cual.
- **Cortafuegos del panel:** abre los puertos **22, 80 y 443** en el grupo de cortafuegos de Vultr, además de `ufw` (sección 3).
- **AVX2:** compruébalo en cuanto entres al servidor:

  **[SERVIDOR]**
  ```sh
  grep -c avx2 /proc/cpuinfo
  ```
  Si da `0`, ese servidor no sirve para el modelo: **destrúyelo** y prueba con otro plan o tipo de CPU.
- **Facturación por horas:** apagar el servidor no detiene el cobro. Al terminar, **destrúyelo** y borra también los snapshots, backups, volúmenes e IP reservadas (sección 12).

## 3. Primer arranque seguro

**[LAPTOP]** Primera conexión, como `root`, con la clave cargada en el panel:
```powershell
ssh -i $HOME\.ssh\becanexo_demo root@<IP>
```

**[SERVIDOR]** (como root) Actualizar y crear un usuario sin privilegios de root:
```sh
apt update && apt full-upgrade -y
apt install -y unattended-upgrades ufw git
adduser becanexo                       # pide una contraseña para sudo: elígela y guárdala en tu gestor de contraseñas
usermod -aG sudo becanexo
rsync --archive --chown=becanexo:becanexo ~/.ssh /home/becanexo
```

**[LAPTOP]** En **otra** ventana, comprueba que entras con el usuario nuevo **antes** de cerrar la sesión de root:
```powershell
ssh -i $HOME\.ssh\becanexo_demo becanexo@<IP>
```

**[SERVIDOR]** (como `becanexo`) Acceso solo por clave, sin root, y cortafuegos con 22, 80 y 443:
```sh
printf 'PermitRootLogin no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n' | sudo tee /etc/ssh/sshd_config.d/99-becanexo.conf
sudo sshd -t && sudo systemctl restart ssh
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

Si el proveedor tiene además un cortafuegos en su panel, abre ahí también 22, 80 y 443. Las actualizaciones de seguridad quedan automáticas con `unattended-upgrades`.

## 4. Instalar Docker y Compose

**[SERVIDOR]** Repositorio oficial de Docker para Ubuntu. La documentación oficial (https://docs.docker.com/engine/install/ubuntu/, revisada el 28/11/2026) usa el archivo `docker.sources`, en formato deb822, en lugar de `docker.list`:
```sh
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker becanexo
exit
```

Vuelve a entrar por SSH para que el grupo `docker` tenga efecto, y comprueba:
```sh
docker version && docker compose version
```

Docker publica sus puertos sin pasar por `ufw`. Aquí solo se publican 80 y 443: la base de datos y la aplicación no tienen puertos publicados.

## 5. Obtener el código

**[SERVIDOR]**
```sh
git clone https://github.com/ajacomeh/BecaNexo.git ~/BecaNexo
cd ~/BecaNexo
git checkout v1.1-entrega || git checkout main      # main solo mientras la etiqueta v1.1-entrega no exista
git log --oneline -1
```

## 6. Crear `deploy/.env` con los valores de servidor

**[SERVIDOR]**
```sh
cd ~/BecaNexo
cp deploy/.env.demo.example deploy/.env
chmod 600 deploy/.env
# Clave secreta y contraseña de base nuevas y aleatorias, escritas directamente en el archivo (no salen en pantalla):
sed -i "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')|" deploy/.env
sed -i "s|^DB_PASSWORD=.*|DB_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')|" deploy/.env
nano deploy/.env
```

En `nano`, deja estos valores, que son los marcados como `[servidor]` en el archivo:

```ini
BECANEXO_SITE_ADDRESS=<DOMINIO>
WEB_PUERTO_HTTP=80
WEB_PUERTO_HTTPS=443
DJANGO_ADMIN_HABILITADO=false
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=<DOMINIO>
DJANGO_CSRF_TRUSTED_ORIGINS=https://<DOMINIO>
BECANEXO_PUBLIC_BASE_URL=https://<DOMINIO>
DJANGO_BEHIND_PROXY=True
DJANGO_NUM_PROXIES=1
DJANGO_SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
DJANGO_SECURE_HSTS_SECONDS=3600
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=False
DJANGO_SECURE_HSTS_PRELOAD=False
RASTREO_WEB_LANZAMIENTO_HABILITADO=False
AVISOS_CORREO_HABILITADOS=False
GMAIL_SMTP_USER=<cuenta Gmail remitente>
GMAIL_APP_PASSWORD=<contraseña de aplicación NUEVA, solo para este demo>
DJANGO_EMAIL_FILE_PATH=
GUNICORN_WORKERS=1
GUNICORN_THREADS=4
```

`DJANGO_SECRET_KEY` y `DB_PASSWORD` ya quedaron rellenas con los dos `sed`: no las cambies. Si cambias `DB_PASSWORD` **después** del primer arranque, la base no la aceptará (ver la sección 13). Para guardar en `nano`, pulsa Ctrl+O y Enter; para salir, Ctrl+X.

**Contraseña de aplicación de Gmail.** Es nueva y se usa solo para este demo:
- **Crearla:**
  1. Con la cuenta remitente, activa la verificación en dos pasos, si no lo está, en https://myaccount.google.com/security.
  2. Entra en https://myaccount.google.com/apppasswords y crea una con el nombre «BecaNexo demo VPS».
  3. Google la muestra una sola vez (16 letras): cópiala **directamente** en `GMAIL_APP_PASSWORD` dentro de `nano`, sin espacios. No la pegues en ningún otro sitio.
- **Revocarla:** en la misma página, elimina «BecaNexo demo VPS». El servidor deja de poder enviar correos al instante, y la contraseña de aplicación local no se ve afectada.

Si prefieres no configurar Gmail, deja `GMAIL_*` vacías y `DJANGO_EMAIL_FILE_PATH=/data/correo`. Así la recuperación de contraseña no envía nada.

> **Nota sobre Gmail.**
> - **Sin correo en el servidor:** deja vacías las variables `GMAIL_*`. Es lo más sencillo: los avisos por correo se demuestran en la laptop.
> - **Con correo:** usa una contraseña de aplicación **nueva y solo para el demo**, y revócala cuando destruyas el servidor (sección 12).
> - **Dónde se escribe:** directamente en el servidor, en `nano`. **Nunca** en un chat ni en Claude Code.

## 7. Levantar la pila y esperar el primer arranque

**[SERVIDOR]**
```sh
cd ~/BecaNexo
docker compose -f deploy/docker-compose.yml up -d --build      # construye las imágenes en el servidor (unos minutos)
docker compose -f deploy/docker-compose.yml logs -f app        # Ctrl+C para dejar de mirar; la pila sigue
```

En los registros de la aplicación debe aparecer, en este orden:
1. `Base de datos disponible.`
2. `AVX2: disponible`
3. `Modelo ausente en el volumen: descargando...`, solo la primera vez (unos 127,5 MB).
4. `Modelo ONNX y tokenizer verificados`
5. `Aplicando migraciones...`
6. `Arrancando gunicorn: 1 proceso(s) x 4 hilos.`

Después revisa el certificado:
```sh
docker compose -f deploy/docker-compose.yml ps                       # app y db «healthy», web «Up»
docker compose -f deploy/docker-compose.yml logs web | grep -i -E "certificate obtained|error"
```

## 8. Copiar los datos y restaurarlos

**[LAPTOP]** PowerShell, desde `D:\Proyectos\BecaNexo`. Primero se genera la copia filtrada, con Docker Desktop iniciado:
```powershell
.\.venv\Scripts\python.exe deploy\copia-filtrada\crear_copia_demo.py --postulante <correo del postulante> --admin <correo del administrador principal> --tercera-cuenta demo-catalogo-administrador@example.com
docker desktop stop
```

Pon **siempre** las tres cuentas:
- `--postulante`: la cuenta postulante del demo.
- `--admin`: el administrador principal.
- `--tercera-cuenta`: el administrador adicional de catálogo de demostración (`demo-catalogo-administrador@example.com`, id 8). Sin este argumento, el script solo elige la tercera cuenta por sí mismo si hay exactamente un administrador más; si no, se detiene.

Los correos reales del postulante y del administrador principal no se escriben aquí porque el repositorio es público: se teclean al ejecutar el comando.

Al final el script muestra la ruta del volcado, por ejemplo `D:\Respaldos_BecaNexo\demo\demo_<fecha>.dump`, y su SHA-256. Luego se copian el volcado y su `.sha256` al servidor:
```powershell
scp -i $HOME\.ssh\becanexo_demo D:\Respaldos_BecaNexo\demo\demo_<fecha>.dump D:\Respaldos_BecaNexo\demo\demo_<fecha>.dump.sha256 becanexo@<IP>:~/
```

**[SERVIDOR]**
```sh
cd ~ && sha256sum -c demo_<fecha>.dump.sha256          # debe decir «La suma coincide» / «OK»
sh ~/BecaNexo/deploy/restaurar-copia.sh ~/demo_<fecha>.dump
rm ~/demo_<fecha>.dump ~/demo_<fecha>.dump.sha256      # ya está en la base; el original sigue en la laptop
```

El restaurador vuelve a comprobar el SHA-256 y termina mostrando `usuarios: 3 · convocatorias: <n>`.

## 9. Cambiar las contraseñas de los administradores (enseguida)

La copia trae las contraseñas **de la base local**. Cámbialas en el servidor por otras fuertes y **distintas de las locales**, tecleándolas tú cuando se pidan: no se ven, no quedan en archivos ni en el historial.

**[SERVIDOR]**
```sh
cd ~/BecaNexo
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del administrador principal>
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del administrador adicional>
# Recomendado también para la cuenta postulante del demo:
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del postulante>
```

**Tras cada restauración (sección 11) hay que repetir este paso.**

## 10. Comprobar desde fuera

**[LAPTOP]** Git Bash, desde `D:\Proyectos\BecaNexo`:
```sh
sh deploy/prueba-de-humo.sh https://<DOMINIO>
```

Debe terminar con `Resultado: todo correcto`. La prueba del límite de intentos deja tu IP sin poder iniciar sesión un rato: **espera 2 minutos sin reintentar; cada intento fallido alarga el bloqueo.**

Después, revisión manual en el navegador, en `https://<DOMINIO>`:
1. El candado HTTPS es válido.
2. Inicias sesión con el postulante y con un administrador, con las contraseñas nuevas.
3. Como postulante, abre «Para ti · IA». La primera vez tarda unos segundos, porque carga el modelo.
4. Abre una beca y revisa la comparación con tu perfil y «Becas similares».
5. En el inicio de sesión, «¿Olvidaste tu contraseña?», pide el correo para el postulante: debe llegar con un enlace `https://<DOMINIO>/restablecer-contrasena#...` y funcionar. Si lo usas, la contraseña cambia: anótala.
6. Como administrador, entra en la gestión de convocatorias y en la de rastreo (`/gestion/rastreo`). «Iniciar rastreo» debe aparecer desactivado.

> **Limitación conocida.** En el demo no se abren los documentos de origen del rastreo: los 149 registros de páginas y PDF de SIAU de la copia de ensayo. El volcado solo lleva sus datos, no los archivos, que viven en el almacén documental de la laptop. Las fichas de las convocatorias se ven completas.

### Datos de ejemplo en el perfil del postulante (último paso)

Hazlo **al final**, después de la restauración definitiva y de las comprobaciones anteriores:

1. Inicia sesión en `https://<DOMINIO>` como el postulante (`<correo del postulante>`).
2. Abre el perfil, sección «Datos personales y residencia».
3. Cambia la **Fecha de nacimiento** por otra del **mismo rango de edad**, para que las reglas de edad den el mismo resultado.
4. Cambia la **Ciudad de residencia** por una de ejemplo.
5. Pulsa «Guardar datos personales».

**Cada restauración posterior (sección 11) devuelve los datos originales:** repite este paso después de cada una.

## 11. Operación del 1 al 10 de diciembre

**[SERVIDOR]**
```sh
cd ~/BecaNexo
docker compose -f deploy/docker-compose.yml ps                       # ¿está arriba?
docker compose -f deploy/docker-compose.yml logs --tail 100 app      # registros recientes (web, db también)
docker stats --no-stream                                             # memoria (la app ronda 500 MB con el modelo)
df -h /                                                              # espacio en disco
docker compose -f deploy/docker-compose.yml restart app              # reiniciar la aplicación
docker compose -f deploy/docker-compose.yml restart                  # reiniciar todo
```

Tras un reinicio del servidor, la pila vuelve sola (`restart: unless-stopped`).

**Refresco final de datos**, antes del 10/12:
1. **[LAPTOP]** Repite la copia filtrada (sección 8) y el `scp`.
2. **[SERVIDOR]** Verifica el SHA-256 y ejecuta `restaurar-copia.sh`. La pila sigue en marcha y solo la aplicación se detiene unos segundos.
3. **[SERVIDOR]** Repite la sección 9 (contraseñas) y la sección 10 (comprobación), incluidos los datos de ejemplo del perfil del postulante, al final.

Las sesiones abiertas se cierran con cada restauración.

## 12. Después de la sustentación

1. **(Opcional) Respaldo final.**

   **[SERVIDOR]**
   ```sh
   cd ~/BecaNexo
   docker compose -f deploy/docker-compose.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > ~/final_demo.dump
   ```

   **[LAPTOP]**
   ```powershell
   scp -i $HOME\.ssh\becanexo_demo becanexo@<IP>:~/final_demo.dump D:\Respaldos_BecaNexo\demo\
   ```
2. **Apagar y borrar los datos.**

   **[SERVIDOR]**
   ```sh
   docker compose -f ~/BecaNexo/deploy/docker-compose.yml down -v
   ```
3. **Destruir el servidor** desde el panel del proveedor (Destroy/Delete), y confirmar que no queden discos, IP reservadas ni copias que sigan facturando.
4. **Revocar la contraseña de aplicación** «BecaNexo demo VPS» en https://myaccount.google.com/apppasswords.
5. **Eliminar el registro DNS**, si creaste uno. Con `sslip.io` no hay nada que borrar.
6. **(Opcional)** Borrar la clave SSH `becanexo_demo` de la laptop y del panel del proveedor.

## 13. Si algo falla

| Síntoma | Qué mirar | Qué hacer |
|---|---|---|
| **La aplicación no arranca** (`app` no llega a «healthy») | `docker compose -f deploy/docker-compose.yml logs app` | **«La base de datos no respondió»:** revisa `db` con `logs db`. **Error de autenticación de la base:** cambiaste `DB_PASSWORD` después del primer arranque; restáurala o, si no hay datos que perder, ejecuta `down -v` y vuelve a levantar la pila. **Error de una variable:** corrige `deploy/.env` y ejecuta `up -d`. |
| **El certificado no se emite** (el navegador avisa o no carga) | `docker compose -f deploy/docker-compose.yml logs web` | **El DNS no apunta a `<IP>`:** espera a que se propague (`nslookup <DOMINIO>`). **Puertos 80 y 443 cerrados** en `ufw` o en el panel: ábrelos. **Límites de emisión** con `sslip.io`: espera o usa un subdominio propio. `BECANEXO_SITE_ADDRESS` debe ser exactamente `<DOMINIO>`. |
| **Falta memoria** (reinicios, errores 502) | `docker stats --no-stream`, `free -h` | Deja `GUNICORN_WORKERS=1`. Añade 2 GB de swap: `sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' \| sudo tee -a /etc/fstab`. Si no basta, pasa a un plan mayor. |
| **El modelo no carga por AVX2** | `logs app` dice «Este procesador no tiene AVX2» | El servidor no sirve para el modelo: crea otro con una CPU x86-64 que tenga AVX2 (comprueba con `grep avx2 /proc/cpuinfo`). |
| **Huellas del modelo distintas** | `logs app` dice «La huella SHA-256 ... no coincide» | Borra solo el volumen del modelo y vuelve a arrancar: `docker compose -f deploy/docker-compose.yml down`, luego `docker volume rm becanexo-demo_modelo` y `up -d`. |
| **La restauración falla** | La salida de `restaurar-copia.sh` | Si el SHA-256 no coincide, vuelve a copiar el volcado con `scp`. Si falla `pg_restore`, la aplicación queda detenida: revisa el error, corrígelo y repite. |
| **No llegan los correos de recuperación** | `logs app` | Revisa `GMAIL_SMTP_USER` y `GMAIL_APP_PASSWORD`, sin espacios, y que `DJANGO_EMAIL_FILE_PATH` esté vacía; reinicia con `up -d`. Si la contraseña de aplicación se revocó, crea otra. |

**Si el demo en la nube no funciona el día de la sustentación**, se usa el plan principal: la ejecución local en la laptop.
