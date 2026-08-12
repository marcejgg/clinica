# Documentación del backend — Clínica

Este documento describe las entidades, relaciones y rutas HTTP definidas en [`app.py`](./app.py) para el manejo de pacientes, personal profesional, historia clínica y usuarios del sistema.

Stack: Flask + Flask-SQLAlchemy + Flask-Migrate, sobre PostgreSQL.

---

## 0. Cómo levantar el backend para probarlo

1. Levantar la base de datos (desde la raíz del proyecto, donde está `docker-compose.yaml`):
   ```bash
   docker compose up -d db
   ```

2. Crear/activar un entorno virtual e instalar dependencias (desde `./backend`):
   ```bash
   python3 -m venv ../.venv        # si todavía no existe
   source ../.venv/bin/activate
   pip install -r requirements.txt
   ```

3. Definir `DATABASE_URL` apuntando al Postgres del `docker-compose` (los valores de usuario/password/db están en `../.env_back`). Como el backend corre en el host y no dentro de la red de docker, el host es `localhost`, no `db`:
   ```bash
   export DATABASE_URL="postgresql://marcegar:test@localhost:5432/clinica"
   ```

4. Ejecutar el servidor:
   ```bash
   python3 app.py
   ```
   Queda escuchando en `http://localhost:5000`. Las tablas se crean automáticamente (`db.create_all()`) si no existen.

---

## 1. Entidades y relaciones

### Diagrama de relaciones

```
Persona (dni) ──┬── medico_tratante_dni ── Paciente
                 ├── profesional_dni ────── Sesiones
                 ├── profesional_informa_dni ── Medicacion
                 └── persona_dni ─────────── Usuario

Paciente (dni) ──┬── paciente_dni ── Diagnostico          (1 a N, cascade delete)
                  ├── paciente_dni ── Sesiones             (1 a N, cascade delete)
                  ├── paciente_dni ── ReunionesFamilia      (1 a N, cascade delete)
                  ├── paciente_dni ── Medicacion            (1 a N, cascade delete)
                  ├── paciente_dni ── Informes              (1 a N, cascade delete)
                  ├── paciente_dni ── ObjetivosTerapeuticos (1 a N, cascade delete)
                  └── PacienteContacto ── Contacto          (N a N, cascade delete del vínculo)
```

"Cascade delete" en un `Paciente` borra sus registros hijos (diagnósticos, sesiones, reuniones, medicaciones, informes, objetivos, vínculos de contacto), pero **nunca** borra en cascada `Persona` ni `Contacto`: esas dos entidades son independientes y pueden estar ligadas a varios pacientes. Si se intenta borrar una `Persona` o un `Contacto` que todavía está referenciado, la base de datos rechaza el borrado (`IntegrityError` → HTTP 400).

### Persona

Profesionales del equipo (médicos, terapeutas, etc.).

| Campo | Tipo | Notas |
|---|---|---|
| `dni` | Integer, PK | |
| `nombre` | String(100), requerido | |
| `apellido` | String(100), requerido | |
| `domicilio` | String(255) | |
| `fecha_nacimiento` | Date | formato `YYYY-MM-DD` |
| `profesion` | String(100) | |
| `matricula` | String(50) | |

### Contacto

Personas de contacto de un paciente (familiares, tutores, etc.). No tiene nombre/apellido propio: se referencia junto al vínculo en `PacienteContacto`.

| Campo | Tipo | Notas |
|---|---|---|
| `dni` | Integer, PK | |
| `domicilio` | String(255) | |
| `telefono` | String(30) | |
| `celular` | String(30) | |
| `mail` | String(120) | |

### Paciente

| Campo | Tipo | Notas |
|---|---|---|
| `dni` | Integer, PK | |
| `nombre` | String(100), requerido | |
| `apellido` | String(100), requerido | |
| `fecha_nacimiento` | Date | |
| `cobertura` | String(100) | obra social / prepaga |
| `numero_afiliado` | String(50) | |
| `servicios_asiste` | String(255) | texto libre |
| `escuela` | String(150) | |
| `medico_tratante_dni` | Integer, FK → `persona.dni` | opcional |
| `alergias` | Text | |
| `prestacion` | String(100) | |
| `area` | String(100) | |

Campos calculados (no son columnas, se derivan en cada `to_dict()`):

- **`diagnostico_mas_reciente`**: el `Diagnostico` del paciente con `fecha` más reciente (o `null` si no tiene ninguno).
- **`medicacion_actual`**: la `Medicacion` del paciente con `fecha` más reciente (o `null`).
- **`familiares_responsables`** (propiedad Python, no incluida en `to_dict`): lista de `Contacto` vinculados con `es_responsable=True`.

### PacienteContacto (tabla de vínculo N a N)

Une `Paciente` y `Contacto`, agregando el tipo de relación y si ese contacto es responsable legal.

| Campo | Tipo | Notas |
|---|---|---|
| `paciente_dni` | Integer, FK → `paciente.dni`, PK compuesta | |
| `contacto_dni` | Integer, FK → `contacto.dni`, PK compuesta | |
| `tipo_relacion` | String(50) | ej. "madre", "padre", "tutor" |
| `es_responsable` | Boolean, default `False` | marca responsables legales |

### Diagnostico

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | autoincremental |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `vencimiento_fecha` | Date | |
| `diagnostico` | Text, requerido | |

### Sesiones

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `profesional_dni` | Integer, FK → `persona.dni` | quién dio la sesión |
| `disciplina` | String(100) | |
| `objetivos_trabajados` | Text | |
| `respuesta_paciente` | Text | |
| `evolucion` | Text | |
| `dificultades` | Text | |
| `recomendaciones` | Text | |
| `proxima_sesion` | Date | |

### ReunionesFamilia

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `participantes` | Text | texto libre (no vinculado a `Persona`/`Contacto`) |
| `motivo` | Text | |
| `temas_tratados` | Text | |
| `acuerdos` | Text | |
| `proxima_reunion` | Date | |

### Medicacion

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `profesional_informa_dni` | Integer, FK → `persona.dni` | quién informa la medicación |
| `medico` | String(150) | texto libre (médico que la prescribe, no vinculado a `Persona`) |
| `medicacion` | String(150), requerido | |
| `dosis` | String(100) | |
| `motivo` | Text | |
| `observaciones` | Text | |

### Informes

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `tipo_de_informe` | String(100) | |
| `objetivos` | Text | |
| `evolucion` | Text | |
| `conclusion` | Text | |

### ObjetivosTerapeuticos

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `paciente_dni` | Integer, FK → `paciente.dni`, requerido | |
| `fecha` | Date, requerido | |
| `comunicacion` | Text | |
| `autonomia` | Text | |
| `motricidad` | Text | |
| `conducta` | Text | |
| `alimentacion` | Text | |
| `integracion_escolar` | Text | |

### Usuario

Usuario del sistema (login). Se vincula a una `Persona` para heredar nombre/apellido.

| Campo | Tipo | Notas |
|---|---|---|
| `id` | Integer, PK | |
| `persona_dni` | Integer, FK → `persona.dni`, requerido | |
| `username` | String(100), único, requerido | |
| `password` | String(255), requerido | el backend **no hashea**; el front debe enviar el password ya hasheado |
| `role` | String(20), default `'profesional'` | |

`to_dict()` agrega `nombre`/`apellido` tomados de la `Persona` vinculada. Con `include_password=True` incluye el campo `password` (no se usa en las rutas actuales, ninguna expone el password por defecto).

> Nota: el modelo `User` original del proyecto (con password en texto plano) se mantiene sin cambios y sin rutas propias — es del sistema anterior y no forma parte de este dominio.

---

## 2. Convención general de rutas

Todas las rutas devuelven y reciben JSON. Los recursos usan el identificador real de cada entidad en la URL (`dni` para `Persona`/`Contacto`/`Paciente`, `id` para el resto).

| Método | Patrón | Acción |
|---|---|---|
| `GET` | `/<entidad>` | listado completo |
| `GET` | `/<entidad>/<id>` | detalle; `404` si no existe |
| `POST` | `/<entidad>` | alta; `201` + objeto creado, o `400` si viola una restricción de la base (duplicado, FK inexistente, etc.) |
| `PUT` | `/<entidad>/<id>` | modificación parcial (solo se actualizan los campos presentes en el body); `404` si no existe |
| `DELETE` | `/<entidad>/<id>` | baja; `204` sin contenido, o `400` si hay registros relacionados que lo impiden |

Fechas: siempre como string `"YYYY-MM-DD"` tanto en las respuestas como en el body de `POST`/`PUT`.

Errores de restricción de base de datos (duplicados, FK inválidas) se capturan como `IntegrityError` y devuelven:
```json
{ "error": "mensaje descriptivo" }
```
con status `400`.

---

## 3. Rutas por entidad

### Persona — `/personas`

| Método | Ruta | Body (POST/PUT) |
|---|---|---|
| GET | `/personas` | — |
| GET | `/personas/<dni>` | — |
| POST | `/personas` | `dni, nombre, apellido, domicilio, fecha_nacimiento, profesion, matricula` |
| PUT | `/personas/<dni>` | cualquiera de los campos anteriores (excepto `dni`) |
| DELETE | `/personas/<dni>` | — (falla con 400 si está referenciada por un paciente, sesión, medicación o usuario) |

### Contacto — `/contactos`

| Método | Ruta | Body (POST/PUT) |
|---|---|---|
| GET | `/contactos` | — |
| GET | `/contactos/<dni>` | — |
| POST | `/contactos` | `dni, domicilio, telefono, celular, mail` |
| PUT | `/contactos/<dni>` | cualquiera de los campos anteriores (excepto `dni`) |
| DELETE | `/contactos/<dni>` | — (falla con 400 si sigue vinculado a algún paciente) |

### Paciente — `/pacientes`

| Método | Ruta | Body (POST/PUT) |
|---|---|---|
| GET | `/pacientes` | — |
| GET | `/pacientes/<dni>` | — (incluye `diagnostico_mas_reciente` y `medicacion_actual` calculados) |
| POST | `/pacientes` | `dni, nombre, apellido, fecha_nacimiento, cobertura, numero_afiliado, servicios_asiste, escuela, medico_tratante_dni, alergias, prestacion, area` |
| PUT | `/pacientes/<dni>` | cualquiera de los campos anteriores (excepto `dni`) |
| DELETE | `/pacientes/<dni>` | — borra en cascada diagnósticos, sesiones, reuniones, medicaciones, informes, objetivos terapéuticos y vínculos de contacto de ese paciente |

### Vínculo Paciente ↔ Contacto — `/pacientes/<paciente_dni>/contactos`

| Método | Ruta | Body |
|---|---|---|
| GET | `/pacientes/<paciente_dni>/contactos` | — lista los vínculos (cada uno incluye el `Contacto` embebido) |
| POST | `/pacientes/<paciente_dni>/contactos` | `contacto_dni` (debe existir, si no 404), `tipo_relacion`, `es_responsable` |
| PUT | `/pacientes/<paciente_dni>/contactos/<contacto_dni>` | `tipo_relacion` y/o `es_responsable` |
| DELETE | `/pacientes/<paciente_dni>/contactos/<contacto_dni>` | desvincula (no borra el `Contacto`) |

### Diagnostico — `/diagnosticos`

| Método | Ruta | Body |
|---|---|---|
| GET | `/diagnosticos` | admite filtro opcional `?paciente_dni=<dni>` |
| GET | `/diagnosticos/<id>` | — |
| POST | `/diagnosticos` | `paciente_dni` (debe existir), `fecha`, `vencimiento_fecha`, `diagnostico` |
| PUT | `/diagnosticos/<id>` | `fecha`, `vencimiento_fecha`, `diagnostico` |
| DELETE | `/diagnosticos/<id>` | — |

### Sesiones — `/sesiones`

| Método | Ruta | Body |
|---|---|---|
| GET | `/sesiones` | admite `?paciente_dni=<dni>` |
| GET | `/sesiones/<id>` | — |
| POST | `/sesiones` | `paciente_dni` (debe existir), `fecha`, `profesional_dni`, `disciplina`, `objetivos_trabajados`, `respuesta_paciente`, `evolucion`, `dificultades`, `recomendaciones`, `proxima_sesion` |
| PUT | `/sesiones/<id>` | mismos campos que POST excepto `paciente_dni` |
| DELETE | `/sesiones/<id>` | — |

### ReunionesFamilia — `/reuniones_familia`

| Método | Ruta | Body |
|---|---|---|
| GET | `/reuniones_familia` | admite `?paciente_dni=<dni>` |
| GET | `/reuniones_familia/<id>` | — |
| POST | `/reuniones_familia` | `paciente_dni` (debe existir), `fecha`, `participantes`, `motivo`, `temas_tratados`, `acuerdos`, `proxima_reunion` |
| PUT | `/reuniones_familia/<id>` | mismos campos que POST excepto `paciente_dni` |
| DELETE | `/reuniones_familia/<id>` | — |

### Medicacion — `/medicaciones`

| Método | Ruta | Body |
|---|---|---|
| GET | `/medicaciones` | admite `?paciente_dni=<dni>` |
| GET | `/medicaciones/<id>` | — |
| POST | `/medicaciones` | `paciente_dni` (debe existir), `fecha`, `profesional_informa_dni`, `medico`, `medicacion`, `dosis`, `motivo`, `observaciones` |
| PUT | `/medicaciones/<id>` | mismos campos que POST excepto `paciente_dni` |
| DELETE | `/medicaciones/<id>` | — |

### Informes — `/informes`

| Método | Ruta | Body |
|---|---|---|
| GET | `/informes` | admite `?paciente_dni=<dni>` |
| GET | `/informes/<id>` | — |
| POST | `/informes` | `paciente_dni` (debe existir), `fecha`, `tipo_de_informe`, `objetivos`, `evolucion`, `conclusion` |
| PUT | `/informes/<id>` | mismos campos que POST excepto `paciente_dni` |
| DELETE | `/informes/<id>` | — |

### ObjetivosTerapeuticos — `/objetivos_terapeuticos`

| Método | Ruta | Body |
|---|---|---|
| GET | `/objetivos_terapeuticos` | admite `?paciente_dni=<dni>` |
| GET | `/objetivos_terapeuticos/<id>` | — |
| POST | `/objetivos_terapeuticos` | `paciente_dni` (debe existir), `fecha`, `comunicacion`, `autonomia`, `motricidad`, `conducta`, `alimentacion`, `integracion_escolar` |
| PUT | `/objetivos_terapeuticos/<id>` | mismos campos que POST excepto `paciente_dni` |
| DELETE | `/objetivos_terapeuticos/<id>` | — |

### Usuario — `/usuarios`

| Método | Ruta | Body |
|---|---|---|
| GET | `/usuarios` | — |
| GET | `/usuarios/<id>` | — |
| POST | `/usuarios` | `persona_dni` (debe existir), `username`, `password` (ya hasheado por el front), `role` (default `"profesional"`) |
| PUT | `/usuarios/<id>` | `persona_dni`, `username`, `password`, `role` |
| DELETE | `/usuarios/<id>` | — |

---

## 4. Ejemplos rápidos (curl)

```bash
# Alta de profesional
curl -X POST http://localhost:5000/personas \
  -H "Content-Type: application/json" \
  -d '{"dni": 30111222, "nombre": "Ana", "apellido": "Gomez", "profesion": "Psicologa", "matricula": "MP1234"}'

# Alta de paciente
curl -X POST http://localhost:5000/pacientes \
  -H "Content-Type: application/json" \
  -d '{"dni": 45123456, "nombre": "Juan", "apellido": "Perez", "medico_tratante_dni": 30111222}'

# Vincular un contacto como responsable
curl -X POST http://localhost:5000/pacientes/45123456/contactos \
  -H "Content-Type: application/json" \
  -d '{"contacto_dni": 27999888, "tipo_relacion": "madre", "es_responsable": true}'

# Listar diagnósticos de un paciente
curl "http://localhost:5000/diagnosticos?paciente_dni=45123456"

# Modificar cobertura de un paciente
curl -X PUT http://localhost:5000/pacientes/45123456 \
  -H "Content-Type: application/json" \
  -d '{"cobertura": "OSDE"}'

# Baja de un paciente (borra en cascada su historia clínica)
curl -X DELETE http://localhost:5000/pacientes/45123456
```
