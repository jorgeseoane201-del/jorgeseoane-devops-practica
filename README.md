# Tienda Online

**Autor:** Jorge Seoane García

## Descripción

API REST desarrollada en Python con FastAPI que simula una tienda online.
Permite gestionar usuarios, productos y pedidos: registrar usuarios, crear,
consultar y eliminar productos, realizar pedidos comprobando el stock y
consultar el historial de pedidos de cada cliente.

Incluye autenticación con tokens JWT: los usuarios se registran con contraseña
(guardada cifrada con bcrypt), inician sesión para obtener un token y lo usan
para acceder a los endpoints protegidos.

## Estructura del proyecto

```
.
├── src/
│   ├── main.py                 # Endpoints de la API (punto de entrada)
│   ├── schemas.py              # Esquemas Pydantic de entrada y salida
│   ├── Models/                 # Clases Usuario, Producto y Pedido
│   └── Services/
│       └── Tienda_service.py   # Lógica de la tienda (TiendaService)
├── requirements.txt            # Dependencias con versiones fijadas
├── Dockerfile                  # Definición de la imagen Docker
└── .dockerignore               # Ficheros excluidos de la imagen
```

## Ejecución local (sin Docker)

```bash
pip install -r requirements.txt
cd src
py -m uvicorn main:app --reload
```

La API queda disponible en http://127.0.0.1:8000/docs

## Docker

### Construir la imagen

Desde la raíz del repositorio:

```bash
docker build -t tienda-online:1.0 .
```

### Ejecutar el contenedor

```bash
docker run -d --name tienda-online -p 8000:8000 tienda-online:1.0
```

Para usar otro puerto dentro del contenedor:

```bash
docker run -d --name tienda-online -p 9000:9000 -e PORT=9000 tienda-online:1.0
```

Ver los logs y parar el contenedor:

```bash
docker logs tienda-online
docker stop tienda-online
docker rm tienda-online
```

### Variables de entorno

| Variable | Valor por defecto | Descripción |
|----------|-------------------|-------------|
| `PORT`   | `8000`            | Puerto en el que escucha la API dentro del contenedor |
| `SECRET_KEY` | Clave solo para desarrollo | Clave con la que se firman los tokens JWT. En producción debe definirse siempre |

Ejemplo pasando la clave secreta al contenedor:

```bash
docker run -d --name tienda-online -p 8000:8000 -e SECRET_KEY=una_clave_larga_y_secreta tienda-online:1.0
```

### Salida esperada y pruebas

Al arrancar, `docker logs tienda-online` debe mostrar algo como:

```
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

Después se puede probar la API:

- Abrir http://localhost:8000/docs para ver y probar todos los endpoints desde el navegador.
- `GET http://localhost:8000/productos` devuelve `[]` al arrancar.
- Crear un cliente (con contraseña):

```bash
curl -X POST http://localhost:8000/usuarios -H "Content-Type: application/json" -d "{\"nombre\": \"Jorge\", \"email\": \"jorge@correo.com\", \"tipo\": \"cliente\", \"dir_postal\": \"C/ Ejemplo 1\", \"password\": \"1234\"}"
```

- Iniciar sesión para obtener el token (devuelve `access_token`):

```bash
curl -X POST http://localhost:8000/token -d "username=jorge@correo.com&password=1234"
```

- Crear un producto, enviando el token (sustituye `TOKEN` por el `access_token` anterior):

```bash
curl -X POST http://localhost:8000/productos -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d "{\"tipo\": \"electronico\", \"nombre\": \"Television\", \"precio\": 659.99, \"stock\": 10, \"meses_garantia\": 24}"
```

- Crear un pedido con los `id` devueltos en las peticiones anteriores:

```bash
curl -X POST http://localhost:8000/pedidos -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d "{\"cliente_id\": ID_CLIENTE, \"items\": [{\"producto_id\": ID_PRODUCTO, \"cantidad\": 2}]}"
```

### Descargar la imagen desde Docker Hub

La imagen está publicada en Docker Hub:

```bash
docker pull jorgeseogar/tienda-online:1.0
docker run -d --name tienda-online -p 8000:8000 jorgeseogar/tienda-online:1.0
```

### Publicar una nueva versión

```bash
docker login
docker tag tienda-online:1.0 jorgeseogar/tienda-online:1.0
docker push jorgeseogar/tienda-online:1.0
```

## Autenticación (JWT)

La API usa tokens JWT para proteger los endpoints que modifican datos.

### Endpoints públicos y protegidos

| Endpoint | Acceso |
|----------|--------|
| `POST /usuarios` | Público (registro) |
| `POST /token` | Público (login) |
| `GET /usuarios`, `GET /usuarios/{usuario_id}` | Público |
| `GET /productos`, `GET /productos/{producto_id}` | Público |
| `GET /usuarios/{cliente_id}/pedidos` | Público |
| `POST /productos` | 🔒 Requiere token |
| `DELETE /productos/{producto_id}` | 🔒 Requiere token |
| `POST /pedidos` | 🔒 Requiere token |

### Cómo usarla

1. Registrar un usuario con `POST /usuarios`, incluyendo `password` (mínimo 4 caracteres).
   Si ya existe un usuario con ese email, devuelve `400`.
2. Obtener un token con `POST /token`, enviando el email como `username` y la contraseña.
   Devuelve `{"access_token": "...", "token_type": "bearer"}`. Si los datos son incorrectos, devuelve `401`.
3. En `/docs`, pulsar **Authorize** e introducir el email y la contraseña: Swagger obtiene el token
   y lo envía automáticamente en los endpoints protegidos.
4. Los endpoints protegidos responden `401` si no se envía token o si es inválido o ha caducado.

### Seguridad

- Las contraseñas nunca se guardan en texto plano: se cifran con **bcrypt** y nunca se devuelven en las respuestas.
- Los tokens se firman con el algoritmo **HS256** y caducan a los **30 minutos**.
- La clave de firma se lee de la variable de entorno `SECRET_KEY`, para no dejar secretos en el código.
