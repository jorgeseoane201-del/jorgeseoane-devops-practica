"""
Antes de nada debemos instalar fastapi uvicorn, después debemos abrir la terminal en esta misma carpeta y ejecutamos
el siguiente comando: py -m uvicorn main:app --reload 
"""

import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt

from Services.Tienda_service import (
    TiendaService,
    NoEncontradoError,
    OperacionNoValidaError,
    StockInsuficienteError,
)
from schemas import (
    UsuarioCreate, UsuarioRead,
    ProductoCreate, ProductoRead,
    PedidoCreate, PedidoRead,
    Token,
)
app = FastAPI(title="Tienda Online")

# Creamos la tienda una sola vez y la usan todos los endpoints.
tienda = TiendaService()

# Configuración de los tokens JWT. La clave secreta se lee de una variable de entorno
SECRET_KEY = os.getenv("SECRET_KEY", "clave-solo-para-desarrollo")
ALGORITHM = "HS256"
MINUTOS_TOKEN = 30

# Indica a FastAPI que el token se consigue en /token (activa el botón Authorize de /docs)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# Lee el token de la petición, lo valida y devuelve el usuario que ha iniciado sesión
def get_current_user(token: str = Depends(oauth2_scheme)):
    error_credenciales = HTTPException(
        status_code=401,
        detail="Token inválido o caducado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        datos = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = datos.get("sub")
    except JWTError:
        raise error_credenciales
    if email is None:
        raise error_credenciales
    usuario = tienda.buscar_por_email(email)
    if usuario is None:
        raise error_credenciales
    return usuario


# Al abrir http://127.0.0.1:8000/ nos lleva directamente a la documentación
@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse(url="/docs")

# Login: recibe email y contraseña y devuelve un token JWT
@app.post("/token", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    usuario = tienda.autenticar(form_data.username, form_data.password)
    if usuario is None:
        raise HTTPException(
            status_code=401,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    caducidad = datetime.now(timezone.utc) + timedelta(minutes=MINUTOS_TOKEN)
    token = jwt.encode({"sub": usuario.email, "exp": caducidad}, SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": token, "token_type": "bearer"}

# Creamos un nuevo usuario
@app.post("/usuarios", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
def nuevo_usuario(usuario: UsuarioCreate):
    try:
        nuevo = tienda.registrar_usuario(usuario.tipo, usuario.nombre, usuario.email, usuario.password, usuario.dir_postal)
    except OperacionNoValidaError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return UsuarioRead.desde_modelo(nuevo)


# Devuelve todos los usuarios
@app.get("/usuarios", response_model=list[UsuarioRead])
def lectura_usuarios():
    return [UsuarioRead.desde_modelo(u) for u in tienda.listar_usuarios()] # Esto de aqui actúa de forma semejante a un for, pero para crear una lista


# Busca un usuario por su id
@app.get("/usuarios/{usuario_id}", response_model=UsuarioRead)
def leer_usuario(usuario_id: int):
    try:
        usuario = tienda.obtener_usuario(usuario_id)
    except NoEncontradoError:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return UsuarioRead.desde_modelo(usuario)


# Crea un producto en la tienda
@app.post("/productos", response_model=ProductoRead, status_code=status.HTTP_201_CREATED)
def create_producto(producto: ProductoCreate, usuario_actual = Depends(get_current_user)):
    nuevo = tienda.crear_producto(
        producto.tipo, producto.nombre, producto.precio, producto.stock,
        meses_garantia=producto.meses_garantia, talla=producto.talla, color=producto.color,
    )
    return ProductoRead.desde_modelo(nuevo)


# Obtener productos
@app.get("/productos", response_model=list[ProductoRead])
def read_productos():
    return [ProductoRead.desde_modelo(p) for p in tienda.listar_productos()]


# Gracias a la ID obtener un producto
@app.get("/productos/{producto_id}", response_model=ProductoRead)
def read_producto(producto_id: int):
    try:
        producto = tienda.obtener_producto(producto_id)
    except NoEncontradoError:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return ProductoRead.desde_modelo(producto)


# Eliminar un producto por su ID
@app.delete("/productos/{producto_id}")
def delete_producto(producto_id: int, usuario_actual = Depends(get_current_user)):
    try:
        tienda.eliminar_producto(producto_id)
    except NoEncontradoError:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return {"message": "Producto eliminado correctamente"}


# Crear un pedido
@app.post("/pedidos", response_model=PedidoRead, status_code=status.HTTP_201_CREATED)
def create_pedido(pedido: PedidoCreate, usuario_actual = Depends(get_current_user)):
    lineas = [(item.producto_id, item.cantidad) for item in pedido.items]
    try:
        nuevo = tienda.realizar_pedido(pedido.cliente_id, lineas)
    except NoEncontradoError as e:          # el cliente o algún producto no existe
        raise HTTPException(status_code=404, detail=str(e))
    except OperacionNoValidaError as e:     # el usuario no es un cliente
        raise HTTPException(status_code=400, detail=str(e))
    except StockInsuficienteError as e:     # no hay unidades suficientes
        raise HTTPException(status_code=409, detail=str(e))
    return PedidoRead.desde_modelo(nuevo)


# Obtener el historial de pedidos de un cliente (ordenado por fecha)
@app.get("/usuarios/{cliente_id}/pedidos", response_model=list[PedidoRead])
def read_pedidos_cliente(cliente_id: int):
    try:
        pedidos = tienda.listar_pedidos_usuario(cliente_id)
    except NoEncontradoError:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    except OperacionNoValidaError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return [PedidoRead.desde_modelo(p) for p in pedidos]
