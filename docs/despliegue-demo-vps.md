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
- [ ] **Opcional, correo en el servidor:** una contraseña de aplicación de Gmail nueva solo para el demo, o la misma que usa la app local. Si es la misma, **no** se revoca al terminar (sección 6).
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

   > **Cuidado con los subdominios gratuitos (DuckDNS y similares).** Chrome y Google Safe Browsing pueden marcar como **«sitio engañoso»** los subdominios gratuitos de servicios como `duckdns.org`, aunque el sitio sea legítimo. El 30/11/2026, Chrome marcaba `becanexo.duckdns.org`, mientras que el nombre `sslip.io` del mismo servidor figuraba sin contenido no seguro.
   > - **Antes de presentar**, consulta cada nombre en https://transparencyreport.google.com/safe-browsing/search.
   > - **Para presentaciones y códigos QR** usa `sslip.io` o un dominio propio, no un subdominio gratuito.
   > - **Ten un plan B:** otro nombre ya configurado (ver la sección 6, «servir varios nombres a la vez») y la ejecución local en la laptop.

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

> **Si `apt update` se queda colgado** en `security.ubuntu.com` (pasó el 30/11/2026: los servidores de Canonical en Londres no respondían desde Vultr, aunque el resto de internet sí), usa para la sección de seguridad el mismo espejo de Vultr que ya usa la sección principal. Antes, guarda una copia:
> ```sh
> cp -p /etc/apt/sources.list.d/ubuntu.sources /etc/apt/sources.list.d/ubuntu.sources.bak
> sed -i 's|^URIs: http://security.ubuntu.com/ubuntu/$|URIs: http://ubuntu.mirror.constant.com/ubuntu/|' /etc/apt/sources.list.d/ubuntu.sources
> apt-get -o Acquire::ForceIPv4=true -o Acquire::http::Timeout=20 -o Acquire::Retries=1 update
> ```
> Con el espejo, `apt update` tardó 6 s. Es un espejo oficial de Ubuntu; sus parches de seguridad pueden llegar con unas horas de retraso, lo que es aceptable para un servidor de dos semanas. La copia `.bak` solo hace falta si el servidor fuera a durar más.
>
> Puede que `full-upgrade` no tenga nada pendiente: `unattended-upgrades` actualiza el sistema durante el primer arranque. Si instaló un núcleo nuevo (existe `/var/run/reboot-required`), reinicia con `systemctl reboot` y vuelve a entrar antes de seguir.

**[LAPTOP]** En **otra** ventana, comprueba que entras con el usuario nuevo **antes** de cerrar la sesión de root:
```powershell
ssh -i $HOME\.ssh\becanexo_demo becanexo@<IP>
```

**[SERVIDOR]** (como `becanexo`) Acceso solo por clave, sin root, y cortafuegos con 22, 80 y 443:
```sh
printf 'PermitRootLogin no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n' | sudo tee /etc/ssh/sshd_config.d/01-becanexo.conf
sudo sshd -T | grep -E '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication) '   # deben decir «no»
sudo sshd -t && sudo systemctl reload ssh
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

**Por qué `01-` y no `99-`:** Ubuntu trae `/etc/ssh/sshd_config.d/50-cloud-init.conf` con `PasswordAuthentication yes`. `sshd` usa el **primer** valor que encuentra y lee esos archivos en orden alfabético, así que con un `99-becanexo.conf` el acceso por contraseña seguiría activo sin avisar. Con `01-` se lee antes. `sshd -T` muestra los valores efectivos: compruébalo **antes** de recargar.

Después, desde la laptop y **con la sesión anterior todavía abierta**, comprueba:
- que `becanexo` entra con su clave;
- que `ssh root@<IP>` responde «Permission denied (publickey)»;
- que el servidor no ofrece contraseña: `ssh -o PubkeyAuthentication=no becanexo@<IP>` también responde «Permission denied (publickey)».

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
GMAIL_SMTP_USER=<cuenta Gmail remitente, o vacío>
GMAIL_APP_PASSWORD=<contraseña de aplicación, o vacío>
DJANGO_EMAIL_FILE_PATH=<vacío CON Gmail; /data/correo SIN Gmail>
GUNICORN_WORKERS=1
GUNICORN_THREADS=4
```

`DJANGO_SECRET_KEY` y `DB_PASSWORD` ya quedaron rellenas con los dos `sed`: no las cambies. Si cambias `DB_PASSWORD` **después** del primer arranque, la base no la aceptará (ver la sección 13). Para guardar en `nano`, pulsa Ctrl+O y Enter; para salir, Ctrl+X.

**Correo en el servidor: tres opciones.**

| Opción | Variables | Al terminar (sección 12) |
|---|---|---|
| **Sin correo** (lo más sencillo; los avisos por correo se demuestran en la laptop) | `GMAIL_*` vacías y `DJANGO_EMAIL_FILE_PATH=/data/correo`. La recuperación de contraseña no envía nada. | Nada que revocar. |
| **Contraseña de aplicación nueva, solo para el demo** | `GMAIL_SMTP_USER`, `GMAIL_APP_PASSWORD` y `DJANGO_EMAIL_FILE_PATH` **vacío** | Revocar «BecaNexo demo VPS». |
| **La misma cuenta y contraseña de aplicación que la app local** | Igual que la anterior | **NO revocarla**: dejaría sin correo a la app local. Al destruir el servidor desaparece la copia de su `deploy/.env`. |

- **`DJANGO_EMAIL_FILE_PATH` tiene prioridad:** si tiene valor, los correos se guardan en esa carpeta del contenedor aunque Gmail esté configurado. Con Gmail tiene que quedar **vacía**.
- **Puerto:** la aplicación usa `smtp.gmail.com:587` con STARTTLS. Vultr bloquea la salida por el 25, pero no el 587. Para comprobarlo antes de configurar: `timeout 10 bash -c '</dev/tcp/smtp.gmail.com/587' && echo abierto`.
- **Crear una contraseña de aplicación nueva:**
  1. Con la cuenta remitente, activa la verificación en dos pasos, si no lo está, en https://myaccount.google.com/security.
  2. Entra en https://myaccount.google.com/apppasswords y crea una con el nombre «BecaNexo demo VPS».
  3. Google la muestra una sola vez (16 letras): cópiala **directamente** en `GMAIL_APP_PASSWORD` dentro de `nano`, sin espacios.
- **Dónde se escribe:** directamente en el servidor, en `nano`. **Nunca** en un chat ni en Claude Code.
- **Si cambias el correo con la pila ya arriba:** basta con `docker compose -f deploy/docker-compose.yml up -d app`, que recrea solo la aplicación. Los datos no cambian.

**HSTS:** `DJANGO_SECURE_HSTS_SECONDS=3600` lo aplica Django, así que la cabecera `Strict-Transport-Security` solo sale en las respuestas de `/api/`. Las páginas del frontend las sirve Caddy y no la llevan. Funciona igual: la redirección de http a https la hace Caddy para todo el sitio. Llevarla a todo el sitio exigiría cambiar el `Caddyfile`.

### Usar otro dominio o servir varios nombres a la vez

`BECANEXO_SITE_ADDRESS` admite **varios nombres separados por coma**: Caddy obtiene un certificado para cada uno. Por ejemplo, el 30/11/2026 el demo pasó de `<IP-con-guiones>.sslip.io` a `becanexo.duckdns.org`, un subdominio gratuito de DuckDNS que apunta a la IP del servidor, conservando sslip.io como respaldo:

```ini
BECANEXO_SITE_ADDRESS=<DOMINIO>, <DOMINIO_DE_RESPALDO>
DJANGO_ALLOWED_HOSTS=<DOMINIO>,<DOMINIO_DE_RESPALDO>
DJANGO_CSRF_TRUSTED_ORIGINS=https://<DOMINIO>,https://<DOMINIO_DE_RESPALDO>
BECANEXO_PUBLIC_BASE_URL=https://<DOMINIO>          # un solo nombre: es el de los enlaces de los correos
```

Para cambiarlo con la pila ya arriba:
1. Comprueba que el nombre nuevo resuelve a `<IP>`, por ejemplo con `dig +short @1.1.1.1 <DOMINIO>` y con otro resolvedor.
2. Guarda una copia del `.env` fuera del repositorio: `mkdir -p ~/respaldo-env && cp -p deploy/.env ~/respaldo-env/`.
3. Cambia las cuatro variables y ejecuta `docker compose -f deploy/docker-compose.yml up -d`, que recrea `app` y `web`.
4. En `logs web` debe aparecer «certificate obtained successfully» para el nombre nuevo.
5. Repite la prueba de humo con el dominio nuevo.
6. Consulta el nombre nuevo en https://transparencyreport.google.com/safe-browsing/search. Chrome marcaba `becanexo.duckdns.org` como «sitio engañoso» (30/11/2026), aunque el sitio era legítimo; los subdominios gratuitos tienen ese riesgo (sección 1, punto 3). Para presentar, usa `sslip.io` o un dominio propio y conserva el otro nombre como respaldo.

Antes de reiniciar puedes validar la lista sin tocar el servicio:
```sh
docker compose -f deploy/docker-compose.yml exec -T -e "BECANEXO_SITE_ADDRESS=<DOMINIO>, <DOMINIO_DE_RESPALDO>" web caddy adapt --config /etc/caddy/Caddyfile
```

## 7. Levantar la pila y esperar el primer arranque

**[SERVIDOR]**
```sh
cd ~/BecaNexo
docker compose -f deploy/docker-compose.yml up -d --build      # construye las imágenes en el servidor (unos 50 s en 2 vCPU)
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

Medido el 30/11/2026 en Vultr (2 vCPU, 4 GB):
- La construcción y el primer arranque tardaron **alrededor de 1 minuto**, incluida la descarga del modelo.
- El pico de memoria fue de unos 960 MiB y el swap no se usó. La imagen de Ubuntu de Vultr ya trae unos 8 GB de swap.
- El certificado de Let's Encrypt se emitió al primer intento.
- Con el modelo cargado, la aplicación ronda los 500 MiB y el servidor queda con unos 2,7 GiB disponibles.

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

**Contenedores ajenos:** si al iniciar Docker Desktop arrancan solos contenedores de otros proyectos (con `restart=always`), detenlos con `docker stop <nombre>`, sin borrarlos, **antes** de generar la copia. Así queda memoria y la máquina virtual de Docker no se reinicia a mitad (ver [copia filtrada](copia-filtrada-demo.md)). Al terminar, `docker desktop stop`.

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

## 9. Cambiar las contraseñas de las tres cuentas (enseguida)

La copia trae las contraseñas **de la base local**. Cámbialas en el servidor por otras fuertes y **distintas de las locales**, tecleándolas tú cuando se pidan: no se ven, no quedan en archivos ni en el historial.

**[SERVIDOR]**
```sh
cd ~/BecaNexo
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del administrador principal>
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del administrador adicional>
# Recomendado también para la cuenta postulante del demo:
docker compose -f deploy/docker-compose.yml exec app python manage.py changepassword <correo del postulante>
```

**Alternativa sin terminal interactiva: `set_password`.** `changepassword` necesita que alguien teclee la contraseña. Si el cambio lo hace un script, o una persona que opera por ti, usa `set_password` dentro del contenedor. La contraseña entra por la entrada estándar y no queda en la línea de órdenes ni en el historial; antes de aplicarla se valida con los validadores de Django:
```sh
read -r -s -p "Contraseña nueva: " CLAVE; echo
printf '%s %s\n' '<correo de la cuenta>' "$CLAVE" | docker compose -f deploy/docker-compose.yml exec -T app python manage.py shell -c "
import sys
from django.contrib.auth.password_validation import validate_password
from usuarios.models import Usuario
correo, clave = sys.stdin.readline().rstrip('\n').split(' ', 1)
u = Usuario.objects.get(email__iexact=correo)
validate_password(clave, user=u)
u.set_password(clave); u.save(update_fields=['password'])
print('contraseña cambiada')"
unset CLAVE
```

**Tras cada restauración (secciones 8 y 11) hay que repetir este paso** para las tres cuentas: la restauración devuelve las contraseñas de la base local. Si usas contraseñas elegidas por ti y guardadas en tu gestor, reaplica esas mismas.

## 10. Comprobar desde fuera

**[LAPTOP]** Git Bash, desde `D:\Proyectos\BecaNexo`:
```sh
sh deploy/prueba-de-humo.sh https://<DOMINIO>
```

Debe terminar con `Resultado: todo correcto`. La prueba del límite de intentos deja tu IP sin poder iniciar sesión un rato: **espera 2 minutos sin reintentar; cada intento fallido alarga el bloqueo.**

El `count=11` de la línea de `/api/becas/` son **solo las vigentes**: es lo que el catálogo muestra por defecto. Con «todas» son 28 (cifras del 30/11/2026; cambian con el catálogo). Qué cuenta cada cifra:

| Cifra | Qué cuenta | Qué excluye |
|---|---|---|
| 75 | Todas las convocatorias registradas | Nada |
| 70 | Validadas (revisadas por el administrador) | Los 5 borradores pendientes |
| 61 | Publicadas (`publicas()`: validadas y activas) | Las 9 validadas retiradas o pausadas |
| 28 | Visibles en el catálogo público con «todas» | Las 33 publicadas sin entidad oferente del catálogo, salvo con `incluir_no_ecuatorianas=true` |
| 11 | Vigentes: lo que el catálogo muestra por defecto | Las 16 cerradas y la 1 sin fecha de cierre |

Después, revisión manual en el navegador, en `https://<DOMINIO>`:
1. El candado HTTPS es válido.
2. Inicias sesión con el postulante y con un administrador, con las contraseñas nuevas.
3. Como postulante, abre «Para ti · IA». La primera vez tarda unos segundos, porque carga el modelo.
4. Abre una beca y revisa la comparación con tu perfil y «Becas similares».
5. **Recuperación de contraseña:**
   - **Con Gmail configurado:** en el inicio de sesión, «¿Olvidaste tu contraseña?», pide el correo para el postulante. Debe llegar con un enlace `https://<DOMINIO>/restablecer-contrasena#...` que funcione. Si lo usas, la contraseña cambia: anótala.
   - **Sin Gmail:** la aplicación responde igual, pero el correo no sale (queda en `/data/correo` dentro del contenedor). No hay nada que comprobar en el buzón.
   - **La aplicación no registra los envíos correctos:** solo deja un aviso en `logs app` («No se pudo enviar el correo…») cuando falla. Sin aviso, unos segundos después de pedirlo, la única confirmación es que el correo llegue.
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
3. **[SERVIDOR]** Repite la sección 9: **reaplica las contraseñas de las tres cuentas**, porque la restauración devuelve las de la base local. Después repite la sección 10 (comprobación), incluidos los datos de ejemplo del perfil del postulante, al final.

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
4. **Contraseña de aplicación de Gmail**, según la opción de la sección 6:
   - si creaste una **solo para el demo**, revoca «BecaNexo demo VPS» en https://myaccount.google.com/apppasswords;
   - si usaste **la misma que la app local**, **no la revoques**: la app local se quedaría sin correo. Su copia en el `deploy/.env` del servidor desaparece al destruirlo.
5. **Eliminar el registro DNS**, si creaste uno. Con DuckDNS, borra el subdominio en https://www.duckdns.org, para que no apunte a una IP que el proveedor reasignará. Con `sslip.io` no hay nada que borrar.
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
| **No llegan los correos de recuperación** | `logs app` (solo muestra los fallos: «No se pudo enviar…») | Revisa `GMAIL_SMTP_USER` y `GMAIL_APP_PASSWORD`, sin espacios, y que `DJANGO_EMAIL_FILE_PATH` esté **vacía**, porque si tiene valor gana sobre Gmail. Recrea con `up -d app`. Comprueba la salida por el 587: `timeout 10 bash -c '</dev/tcp/smtp.gmail.com/587'`. Si la contraseña de aplicación se revocó, crea otra. |
| **`apt update` se queda colgado** | `ps` muestra `apt-get update` y `methods/http` durante minutos | Canonical no responde desde el servidor: detén el proceso, usa el espejo de Vultr para `noble-security` (nota de la sección 3) y repite con `-o Acquire::http::Timeout=20 -o Acquire::Retries=1`. |
| **El SSH sigue aceptando contraseña** | `sudo sshd -T \| grep passwordauthentication` dice `yes` | El archivo propio se llama `99-…` y `50-cloud-init.conf` se lee antes. Renómbralo a `01-becanexo.conf` y recarga con `sudo systemctl reload ssh`. |

**Si el demo en la nube no funciona el día de la sustentación**, se usa el plan principal: la ejecución local en la laptop.
