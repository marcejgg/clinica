from flask import Flask, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from sqlalchemy import extract
from sqlalchemy.exc import IntegrityError
import os
from pprint import pprint
from datetime import datetime
from dotenv import load_dotenv 

load_dotenv()

app = Flask(__name__)

# Database URL from environment variable
database_url = os.getenv('DATABASE_URL')

if database_url:
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    raise ValueError("DATABASE_URL environment variable is not set.")

# Database Configuration
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='profesor')
    def to_dict(self, include_password=False):
        data = {
            "id": self.id,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "username": self.username,
            "role": self.role
        }
        if include_password:
            data["password"] = self.password
            
        return data

# ---- Modelos Clinica ----

class Persona(db.Model):
    dni = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    domicilio = db.Column(db.String(255), nullable=True)
    fecha_nacimiento = db.Column(db.Date, nullable=True)
    profesion = db.Column(db.String(100), nullable=True)
    matricula = db.Column(db.String(50), nullable=True)

    def to_dict(self):
        return {
            "dni": self.dni,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "domicilio": self.domicilio,
            "fecha_nacimiento": self.fecha_nacimiento.strftime("%Y-%m-%d") if self.fecha_nacimiento else None,
            "profesion": self.profesion,
            "matricula": self.matricula
        }


class Contacto(db.Model):
    dni = db.Column(db.Integer, primary_key=True)
    domicilio = db.Column(db.String(255), nullable=True)
    telefono = db.Column(db.String(30), nullable=True)
    celular = db.Column(db.String(30), nullable=True)
    mail = db.Column(db.String(120), nullable=True)

    def to_dict(self):
        return {
            "dni": self.dni,
            "domicilio": self.domicilio,
            "telefono": self.telefono,
            "celular": self.celular,
            "mail": self.mail
        }


class Paciente(db.Model):
    dni = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    apellido = db.Column(db.String(100), nullable=False)
    fecha_nacimiento = db.Column(db.Date, nullable=True)
    cobertura = db.Column(db.String(100), nullable=True)
    numero_afiliado = db.Column(db.String(50), nullable=True)
    servicios_asiste = db.Column(db.String(255), nullable=True)
    escuela = db.Column(db.String(150), nullable=True)
    medico_tratante_dni = db.Column(db.Integer, db.ForeignKey('persona.dni'), nullable=True)
    alergias = db.Column(db.Text, nullable=True)
    prestacion = db.Column(db.String(100), nullable=True)
    area = db.Column(db.String(100), nullable=True)

    medico_tratante = db.relationship('Persona', foreign_keys=[medico_tratante_dni])
    diagnosticos = db.relationship('Diagnostico', backref='paciente', lazy=True, cascade="all, delete-orphan")
    sesiones = db.relationship('Sesiones', backref='paciente', lazy=True, cascade="all, delete-orphan")
    reuniones_familia = db.relationship('ReunionesFamilia', backref='paciente', lazy=True, cascade="all, delete-orphan")
    medicaciones = db.relationship('Medicacion', backref='paciente', lazy=True, cascade="all, delete-orphan")
    informes = db.relationship('Informes', backref='paciente', lazy=True, cascade="all, delete-orphan")
    objetivos_terapeuticos = db.relationship('ObjetivosTerapeuticos', backref='paciente', lazy=True, cascade="all, delete-orphan")
    contactos_rel = db.relationship('PacienteContacto', backref='paciente', lazy=True, cascade="all, delete-orphan")

    @property
    def diagnostico_mas_reciente(self):
        if not self.diagnosticos:
            return None
        return max(self.diagnosticos, key=lambda d: d.fecha)

    @property
    def medicacion_actual(self):
        if not self.medicaciones:
            return None
        return max(self.medicaciones, key=lambda m: m.fecha)

    @property
    def familiares_responsables(self):
        return [pc.contacto for pc in self.contactos_rel if pc.es_responsable]

    def to_dict(self):
        return {
            "dni": self.dni,
            "nombre": self.nombre,
            "apellido": self.apellido,
            "fecha_nacimiento": self.fecha_nacimiento.strftime("%Y-%m-%d") if self.fecha_nacimiento else None,
            "cobertura": self.cobertura,
            "numero_afiliado": self.numero_afiliado,
            "servicios_asiste": self.servicios_asiste,
            "escuela": self.escuela,
            "medico_tratante_dni": self.medico_tratante_dni,
            "alergias": self.alergias,
            "prestacion": self.prestacion,
            "area": self.area,
            "diagnostico_mas_reciente": self.diagnostico_mas_reciente.to_dict() if self.diagnostico_mas_reciente else None,
            "medicacion_actual": self.medicacion_actual.to_dict() if self.medicacion_actual else None
        }


class PacienteContacto(db.Model):
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), primary_key=True)
    contacto_dni = db.Column(db.Integer, db.ForeignKey('contacto.dni'), primary_key=True)
    tipo_relacion = db.Column(db.String(50), nullable=True)
    es_responsable = db.Column(db.Boolean, nullable=False, default=False)

    contacto = db.relationship('Contacto', backref='pacientes_rel')

    def to_dict(self):
        return {
            "paciente_dni": self.paciente_dni,
            "contacto_dni": self.contacto_dni,
            "tipo_relacion": self.tipo_relacion,
            "es_responsable": self.es_responsable,
            "contacto": self.contacto.to_dict() if self.contacto else None
        }


class Diagnostico(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    vencimiento_fecha = db.Column(db.Date, nullable=True)
    diagnostico = db.Column(db.Text, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "vencimiento_fecha": self.vencimiento_fecha.strftime("%Y-%m-%d") if self.vencimiento_fecha else None,
            "diagnostico": self.diagnostico
        }


class Sesiones(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    profesional_dni = db.Column(db.Integer, db.ForeignKey('persona.dni'), nullable=True)
    disciplina = db.Column(db.String(100), nullable=True)
    objetivos_trabajados = db.Column(db.Text, nullable=True)
    respuesta_paciente = db.Column(db.Text, nullable=True)
    evolucion = db.Column(db.Text, nullable=True)
    dificultades = db.Column(db.Text, nullable=True)
    recomendaciones = db.Column(db.Text, nullable=True)
    proxima_sesion = db.Column(db.Date, nullable=True)

    profesional = db.relationship('Persona', foreign_keys=[profesional_dni])

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "profesional_dni": self.profesional_dni,
            "disciplina": self.disciplina,
            "objetivos_trabajados": self.objetivos_trabajados,
            "respuesta_paciente": self.respuesta_paciente,
            "evolucion": self.evolucion,
            "dificultades": self.dificultades,
            "recomendaciones": self.recomendaciones,
            "proxima_sesion": self.proxima_sesion.strftime("%Y-%m-%d") if self.proxima_sesion else None
        }


class ReunionesFamilia(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    participantes = db.Column(db.Text, nullable=True)
    motivo = db.Column(db.Text, nullable=True)
    temas_tratados = db.Column(db.Text, nullable=True)
    acuerdos = db.Column(db.Text, nullable=True)
    proxima_reunion = db.Column(db.Date, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "participantes": self.participantes,
            "motivo": self.motivo,
            "temas_tratados": self.temas_tratados,
            "acuerdos": self.acuerdos,
            "proxima_reunion": self.proxima_reunion.strftime("%Y-%m-%d") if self.proxima_reunion else None
        }


class Medicacion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    profesional_informa_dni = db.Column(db.Integer, db.ForeignKey('persona.dni'), nullable=True)
    medico = db.Column(db.String(150), nullable=True)
    medicacion = db.Column(db.String(150), nullable=False)
    dosis = db.Column(db.String(100), nullable=True)
    motivo = db.Column(db.Text, nullable=True)
    observaciones = db.Column(db.Text, nullable=True)

    profesional_informa = db.relationship('Persona', foreign_keys=[profesional_informa_dni])

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "profesional_informa_dni": self.profesional_informa_dni,
            "medico": self.medico,
            "medicacion": self.medicacion,
            "dosis": self.dosis,
            "motivo": self.motivo,
            "observaciones": self.observaciones
        }


class Informes(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    tipo_de_informe = db.Column(db.String(100), nullable=True)
    objetivos = db.Column(db.Text, nullable=True)
    evolucion = db.Column(db.Text, nullable=True)
    conclusion = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "tipo_de_informe": self.tipo_de_informe,
            "objetivos": self.objetivos,
            "evolucion": self.evolucion,
            "conclusion": self.conclusion
        }


class ObjetivosTerapeuticos(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    paciente_dni = db.Column(db.Integer, db.ForeignKey('paciente.dni'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    comunicacion = db.Column(db.Text, nullable=True)
    autonomia = db.Column(db.Text, nullable=True)
    motricidad = db.Column(db.Text, nullable=True)
    conducta = db.Column(db.Text, nullable=True)
    alimentacion = db.Column(db.Text, nullable=True)
    integracion_escolar = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "paciente_dni": self.paciente_dni,
            "fecha": self.fecha.strftime("%Y-%m-%d") if self.fecha else None,
            "comunicacion": self.comunicacion,
            "autonomia": self.autonomia,
            "motricidad": self.motricidad,
            "conducta": self.conducta,
            "alimentacion": self.alimentacion,
            "integracion_escolar": self.integracion_escolar
        }


class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_dni = db.Column(db.Integer, db.ForeignKey('persona.dni'), nullable=False)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='profesional')

    persona = db.relationship('Persona', backref='usuarios')

    def to_dict(self, include_password=False):
        data = {
            "id": self.id,
            "persona_dni": self.persona_dni,
            "nombre": self.persona.nombre if self.persona else None,
            "apellido": self.persona.apellido if self.persona else None,
            "username": self.username,
            "role": self.role
        }
        if include_password:
            data["password"] = self.password
        return data

# Create database tables
with app.app_context():
    db.create_all()

# Routes

def parse_date(value):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()


# --- Persona ---

@app.route('/personas', methods=['GET'])
def listar_personas():
    return jsonify([p.to_dict() for p in Persona.query.all()])


@app.route('/personas/<int:dni>', methods=['GET'])
def obtener_persona(dni):
    return jsonify(Persona.query.get_or_404(dni).to_dict())


@app.route('/personas', methods=['POST'])
def crear_persona():
    data = request.get_json()
    persona = Persona(
        dni=data.get('dni'),
        nombre=data.get('nombre'),
        apellido=data.get('apellido'),
        domicilio=data.get('domicilio'),
        fecha_nacimiento=parse_date(data.get('fecha_nacimiento')),
        profesion=data.get('profesion'),
        matricula=data.get('matricula')
    )
    db.session.add(persona)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear la persona (dni duplicado o datos inválidos)"}), 400
    return jsonify(persona.to_dict()), 201


@app.route('/personas/<int:dni>', methods=['PUT'])
def modificar_persona(dni):
    persona = Persona.query.get_or_404(dni)
    data = request.get_json()
    for campo in ['nombre', 'apellido', 'domicilio', 'profesion', 'matricula']:
        if campo in data:
            setattr(persona, campo, data[campo])
    if 'fecha_nacimiento' in data:
        persona.fecha_nacimiento = parse_date(data['fecha_nacimiento'])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo modificar la persona"}), 400
    return jsonify(persona.to_dict())


@app.route('/personas/<int:dni>', methods=['DELETE'])
def eliminar_persona(dni):
    persona = Persona.query.get_or_404(dni)
    db.session.delete(persona)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo eliminar la persona (tiene registros relacionados)"}), 400
    return '', 204


# --- Contacto ---

@app.route('/contactos', methods=['GET'])
def listar_contactos():
    return jsonify([c.to_dict() for c in Contacto.query.all()])


@app.route('/contactos/<int:dni>', methods=['GET'])
def obtener_contacto(dni):
    return jsonify(Contacto.query.get_or_404(dni).to_dict())


@app.route('/contactos', methods=['POST'])
def crear_contacto():
    data = request.get_json()
    contacto = Contacto(
        dni=data.get('dni'),
        domicilio=data.get('domicilio'),
        telefono=data.get('telefono'),
        celular=data.get('celular'),
        mail=data.get('mail')
    )
    db.session.add(contacto)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el contacto (dni duplicado o datos inválidos)"}), 400
    return jsonify(contacto.to_dict()), 201


@app.route('/contactos/<int:dni>', methods=['PUT'])
def modificar_contacto(dni):
    contacto = Contacto.query.get_or_404(dni)
    data = request.get_json()
    for campo in ['domicilio', 'telefono', 'celular', 'mail']:
        if campo in data:
            setattr(contacto, campo, data[campo])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo modificar el contacto"}), 400
    return jsonify(contacto.to_dict())


@app.route('/contactos/<int:dni>', methods=['DELETE'])
def eliminar_contacto(dni):
    contacto = Contacto.query.get_or_404(dni)
    db.session.delete(contacto)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo eliminar el contacto (tiene pacientes relacionados)"}), 400
    return '', 204


# --- Paciente ---

@app.route('/pacientes', methods=['GET'])
def listar_pacientes():
    return jsonify([p.to_dict() for p in Paciente.query.all()])


@app.route('/pacientes/<int:dni>', methods=['GET'])
def obtener_paciente(dni):
    return jsonify(Paciente.query.get_or_404(dni).to_dict())


@app.route('/pacientes', methods=['POST'])
def crear_paciente():
    data = request.get_json()
    paciente = Paciente(
        dni=data.get('dni'),
        nombre=data.get('nombre'),
        apellido=data.get('apellido'),
        fecha_nacimiento=parse_date(data.get('fecha_nacimiento')),
        cobertura=data.get('cobertura'),
        numero_afiliado=data.get('numero_afiliado'),
        servicios_asiste=data.get('servicios_asiste'),
        escuela=data.get('escuela'),
        medico_tratante_dni=data.get('medico_tratante_dni'),
        alergias=data.get('alergias'),
        prestacion=data.get('prestacion'),
        area=data.get('area')
    )
    db.session.add(paciente)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el paciente (dni duplicado o datos inválidos)"}), 400
    return jsonify(paciente.to_dict()), 201


@app.route('/pacientes/<int:dni>', methods=['PUT'])
def modificar_paciente(dni):
    paciente = Paciente.query.get_or_404(dni)
    data = request.get_json()
    for campo in ['nombre', 'apellido', 'cobertura', 'numero_afiliado', 'servicios_asiste',
                  'escuela', 'medico_tratante_dni', 'alergias', 'prestacion', 'area']:
        if campo in data:
            setattr(paciente, campo, data[campo])
    if 'fecha_nacimiento' in data:
        paciente.fecha_nacimiento = parse_date(data['fecha_nacimiento'])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo modificar el paciente"}), 400
    return jsonify(paciente.to_dict())


@app.route('/pacientes/<int:dni>', methods=['DELETE'])
def eliminar_paciente(dni):
    paciente = Paciente.query.get_or_404(dni)
    db.session.delete(paciente)
    db.session.commit()
    return '', 204


# --- Paciente <-> Contacto ---

@app.route('/pacientes/<int:paciente_dni>/contactos', methods=['GET'])
def listar_contactos_paciente(paciente_dni):
    Paciente.query.get_or_404(paciente_dni)
    vinculos = PacienteContacto.query.filter_by(paciente_dni=paciente_dni).all()
    return jsonify([v.to_dict() for v in vinculos])


@app.route('/pacientes/<int:paciente_dni>/contactos', methods=['POST'])
def vincular_contacto(paciente_dni):
    Paciente.query.get_or_404(paciente_dni)
    data = request.get_json()
    Contacto.query.get_or_404(data.get('contacto_dni'))
    vinculo = PacienteContacto(
        paciente_dni=paciente_dni,
        contacto_dni=data.get('contacto_dni'),
        tipo_relacion=data.get('tipo_relacion'),
        es_responsable=data.get('es_responsable', False)
    )
    db.session.add(vinculo)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo vincular el contacto (ya existe el vínculo o datos inválidos)"}), 400
    return jsonify(vinculo.to_dict()), 201


@app.route('/pacientes/<int:paciente_dni>/contactos/<int:contacto_dni>', methods=['PUT'])
def modificar_vinculo_contacto(paciente_dni, contacto_dni):
    vinculo = PacienteContacto.query.get_or_404((paciente_dni, contacto_dni))
    data = request.get_json()
    if 'tipo_relacion' in data:
        vinculo.tipo_relacion = data['tipo_relacion']
    if 'es_responsable' in data:
        vinculo.es_responsable = data['es_responsable']
    db.session.commit()
    return jsonify(vinculo.to_dict())


@app.route('/pacientes/<int:paciente_dni>/contactos/<int:contacto_dni>', methods=['DELETE'])
def desvincular_contacto(paciente_dni, contacto_dni):
    vinculo = PacienteContacto.query.get_or_404((paciente_dni, contacto_dni))
    db.session.delete(vinculo)
    db.session.commit()
    return '', 204


# --- Diagnostico ---

@app.route('/diagnosticos', methods=['GET'])
def listar_diagnosticos():
    query = Diagnostico.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([d.to_dict() for d in query.all()])


@app.route('/diagnosticos/<int:id>', methods=['GET'])
def obtener_diagnostico(id):
    return jsonify(Diagnostico.query.get_or_404(id).to_dict())


@app.route('/diagnosticos', methods=['POST'])
def crear_diagnostico():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    diagnostico = Diagnostico(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        vencimiento_fecha=parse_date(data.get('vencimiento_fecha')),
        diagnostico=data.get('diagnostico')
    )
    db.session.add(diagnostico)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el diagnóstico (datos inválidos)"}), 400
    return jsonify(diagnostico.to_dict()), 201


@app.route('/diagnosticos/<int:id>', methods=['PUT'])
def modificar_diagnostico(id):
    diagnostico = Diagnostico.query.get_or_404(id)
    data = request.get_json()
    if 'diagnostico' in data:
        diagnostico.diagnostico = data['diagnostico']
    if 'fecha' in data:
        diagnostico.fecha = parse_date(data['fecha'])
    if 'vencimiento_fecha' in data:
        diagnostico.vencimiento_fecha = parse_date(data['vencimiento_fecha'])
    db.session.commit()
    return jsonify(diagnostico.to_dict())


@app.route('/diagnosticos/<int:id>', methods=['DELETE'])
def eliminar_diagnostico(id):
    diagnostico = Diagnostico.query.get_or_404(id)
    db.session.delete(diagnostico)
    db.session.commit()
    return '', 204


# --- Sesiones ---

@app.route('/sesiones', methods=['GET'])
def listar_sesiones():
    query = Sesiones.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([s.to_dict() for s in query.all()])


@app.route('/sesiones/<int:id>', methods=['GET'])
def obtener_sesion(id):
    return jsonify(Sesiones.query.get_or_404(id).to_dict())


@app.route('/sesiones', methods=['POST'])
def crear_sesion():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    sesion = Sesiones(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        profesional_dni=data.get('profesional_dni'),
        disciplina=data.get('disciplina'),
        objetivos_trabajados=data.get('objetivos_trabajados'),
        respuesta_paciente=data.get('respuesta_paciente'),
        evolucion=data.get('evolucion'),
        dificultades=data.get('dificultades'),
        recomendaciones=data.get('recomendaciones'),
        proxima_sesion=parse_date(data.get('proxima_sesion'))
    )
    db.session.add(sesion)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear la sesión (datos inválidos)"}), 400
    return jsonify(sesion.to_dict()), 201


@app.route('/sesiones/<int:id>', methods=['PUT'])
def modificar_sesion(id):
    sesion = Sesiones.query.get_or_404(id)
    data = request.get_json()
    for campo in ['profesional_dni', 'disciplina', 'objetivos_trabajados', 'respuesta_paciente',
                  'evolucion', 'dificultades', 'recomendaciones']:
        if campo in data:
            setattr(sesion, campo, data[campo])
    if 'fecha' in data:
        sesion.fecha = parse_date(data['fecha'])
    if 'proxima_sesion' in data:
        sesion.proxima_sesion = parse_date(data['proxima_sesion'])
    db.session.commit()
    return jsonify(sesion.to_dict())


@app.route('/sesiones/<int:id>', methods=['DELETE'])
def eliminar_sesion(id):
    sesion = Sesiones.query.get_or_404(id)
    db.session.delete(sesion)
    db.session.commit()
    return '', 204


# --- ReunionesFamilia ---

@app.route('/reuniones_familia', methods=['GET'])
def listar_reuniones_familia():
    query = ReunionesFamilia.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([r.to_dict() for r in query.all()])


@app.route('/reuniones_familia/<int:id>', methods=['GET'])
def obtener_reunion_familia(id):
    return jsonify(ReunionesFamilia.query.get_or_404(id).to_dict())


@app.route('/reuniones_familia', methods=['POST'])
def crear_reunion_familia():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    reunion = ReunionesFamilia(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        participantes=data.get('participantes'),
        motivo=data.get('motivo'),
        temas_tratados=data.get('temas_tratados'),
        acuerdos=data.get('acuerdos'),
        proxima_reunion=parse_date(data.get('proxima_reunion'))
    )
    db.session.add(reunion)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear la reunión (datos inválidos)"}), 400
    return jsonify(reunion.to_dict()), 201


@app.route('/reuniones_familia/<int:id>', methods=['PUT'])
def modificar_reunion_familia(id):
    reunion = ReunionesFamilia.query.get_or_404(id)
    data = request.get_json()
    for campo in ['participantes', 'motivo', 'temas_tratados', 'acuerdos']:
        if campo in data:
            setattr(reunion, campo, data[campo])
    if 'fecha' in data:
        reunion.fecha = parse_date(data['fecha'])
    if 'proxima_reunion' in data:
        reunion.proxima_reunion = parse_date(data['proxima_reunion'])
    db.session.commit()
    return jsonify(reunion.to_dict())


@app.route('/reuniones_familia/<int:id>', methods=['DELETE'])
def eliminar_reunion_familia(id):
    reunion = ReunionesFamilia.query.get_or_404(id)
    db.session.delete(reunion)
    db.session.commit()
    return '', 204


# --- Medicacion ---

@app.route('/medicaciones', methods=['GET'])
def listar_medicaciones():
    query = Medicacion.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([m.to_dict() for m in query.all()])


@app.route('/medicaciones/<int:id>', methods=['GET'])
def obtener_medicacion(id):
    return jsonify(Medicacion.query.get_or_404(id).to_dict())


@app.route('/medicaciones', methods=['POST'])
def crear_medicacion():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    medicacion = Medicacion(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        profesional_informa_dni=data.get('profesional_informa_dni'),
        medico=data.get('medico'),
        medicacion=data.get('medicacion'),
        dosis=data.get('dosis'),
        motivo=data.get('motivo'),
        observaciones=data.get('observaciones')
    )
    db.session.add(medicacion)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear la medicación (datos inválidos)"}), 400
    return jsonify(medicacion.to_dict()), 201


@app.route('/medicaciones/<int:id>', methods=['PUT'])
def modificar_medicacion(id):
    medicacion = Medicacion.query.get_or_404(id)
    data = request.get_json()
    for campo in ['profesional_informa_dni', 'medico', 'medicacion', 'dosis', 'motivo', 'observaciones']:
        if campo in data:
            setattr(medicacion, campo, data[campo])
    if 'fecha' in data:
        medicacion.fecha = parse_date(data['fecha'])
    db.session.commit()
    return jsonify(medicacion.to_dict())


@app.route('/medicaciones/<int:id>', methods=['DELETE'])
def eliminar_medicacion(id):
    medicacion = Medicacion.query.get_or_404(id)
    db.session.delete(medicacion)
    db.session.commit()
    return '', 204


# --- Informes ---

@app.route('/informes', methods=['GET'])
def listar_informes():
    query = Informes.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([i.to_dict() for i in query.all()])


@app.route('/informes/<int:id>', methods=['GET'])
def obtener_informe(id):
    return jsonify(Informes.query.get_or_404(id).to_dict())


@app.route('/informes', methods=['POST'])
def crear_informe():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    informe = Informes(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        tipo_de_informe=data.get('tipo_de_informe'),
        objetivos=data.get('objetivos'),
        evolucion=data.get('evolucion'),
        conclusion=data.get('conclusion')
    )
    db.session.add(informe)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el informe (datos inválidos)"}), 400
    return jsonify(informe.to_dict()), 201


@app.route('/informes/<int:id>', methods=['PUT'])
def modificar_informe(id):
    informe = Informes.query.get_or_404(id)
    data = request.get_json()
    for campo in ['tipo_de_informe', 'objetivos', 'evolucion', 'conclusion']:
        if campo in data:
            setattr(informe, campo, data[campo])
    if 'fecha' in data:
        informe.fecha = parse_date(data['fecha'])
    db.session.commit()
    return jsonify(informe.to_dict())


@app.route('/informes/<int:id>', methods=['DELETE'])
def eliminar_informe(id):
    informe = Informes.query.get_or_404(id)
    db.session.delete(informe)
    db.session.commit()
    return '', 204


# --- ObjetivosTerapeuticos ---

@app.route('/objetivos_terapeuticos', methods=['GET'])
def listar_objetivos_terapeuticos():
    query = ObjetivosTerapeuticos.query
    paciente_dni = request.args.get('paciente_dni')
    if paciente_dni:
        query = query.filter_by(paciente_dni=paciente_dni)
    return jsonify([o.to_dict() for o in query.all()])


@app.route('/objetivos_terapeuticos/<int:id>', methods=['GET'])
def obtener_objetivos_terapeuticos(id):
    return jsonify(ObjetivosTerapeuticos.query.get_or_404(id).to_dict())


@app.route('/objetivos_terapeuticos', methods=['POST'])
def crear_objetivos_terapeuticos():
    data = request.get_json()
    Paciente.query.get_or_404(data.get('paciente_dni'))
    objetivos = ObjetivosTerapeuticos(
        paciente_dni=data.get('paciente_dni'),
        fecha=parse_date(data.get('fecha')),
        comunicacion=data.get('comunicacion'),
        autonomia=data.get('autonomia'),
        motricidad=data.get('motricidad'),
        conducta=data.get('conducta'),
        alimentacion=data.get('alimentacion'),
        integracion_escolar=data.get('integracion_escolar')
    )
    db.session.add(objetivos)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el registro de objetivos terapéuticos (datos inválidos)"}), 400
    return jsonify(objetivos.to_dict()), 201


@app.route('/objetivos_terapeuticos/<int:id>', methods=['PUT'])
def modificar_objetivos_terapeuticos(id):
    objetivos = ObjetivosTerapeuticos.query.get_or_404(id)
    data = request.get_json()
    for campo in ['comunicacion', 'autonomia', 'motricidad', 'conducta', 'alimentacion', 'integracion_escolar']:
        if campo in data:
            setattr(objetivos, campo, data[campo])
    if 'fecha' in data:
        objetivos.fecha = parse_date(data['fecha'])
    db.session.commit()
    return jsonify(objetivos.to_dict())


@app.route('/objetivos_terapeuticos/<int:id>', methods=['DELETE'])
def eliminar_objetivos_terapeuticos(id):
    objetivos = ObjetivosTerapeuticos.query.get_or_404(id)
    db.session.delete(objetivos)
    db.session.commit()
    return '', 204


# --- Usuario ---

@app.route('/usuarios', methods=['GET'])
def listar_usuarios():
    return jsonify([u.to_dict() for u in Usuario.query.all()])


@app.route('/usuarios/<int:id>', methods=['GET'])
def obtener_usuario(id):
    return jsonify(Usuario.query.get_or_404(id).to_dict())


@app.route('/usuarios', methods=['POST'])
def crear_usuario():
    data = request.get_json()
    Persona.query.get_or_404(data.get('persona_dni'))
    usuario = Usuario(
        persona_dni=data.get('persona_dni'),
        username=data.get('username'),
        password=data.get('password'),
        role=data.get('role', 'profesional')
    )
    db.session.add(usuario)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo crear el usuario (username duplicado o datos inválidos)"}), 400
    return jsonify(usuario.to_dict()), 201


@app.route('/usuarios/<int:id>', methods=['PUT'])
def modificar_usuario(id):
    usuario = Usuario.query.get_or_404(id)
    data = request.get_json()
    for campo in ['persona_dni', 'username', 'password', 'role']:
        if campo in data:
            setattr(usuario, campo, data[campo])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo modificar el usuario"}), 400
    return jsonify(usuario.to_dict())


@app.route('/usuarios/<int:id>', methods=['DELETE'])
def eliminar_usuario(id):
    usuario = Usuario.query.get_or_404(id)
    db.session.delete(usuario)
    db.session.commit()
    return '', 204


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
