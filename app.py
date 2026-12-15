import base64
import os
import uuid
from functools import wraps
from pathlib import Path
import cloudinary
import cloudinary.uploader
from dotenv import load_dotenv
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-key")
app.config["ADMIN_PASSWORD"] = os.getenv("ADMIN_PASSWORD", "admin123")
app.config["DEFAULT_WHATSAPP"] = os.getenv("WHATSAPP_PHONE", "593999999999")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

db_dir = Path(app.root_path) / "database"
db_dir.mkdir(parents=True, exist_ok=True)
db_file = (db_dir / "tienda_demo.db").resolve().as_posix()

uploads_dir = Path(app.root_path) / "static" / "uploads"
uploads_dir.mkdir(parents=True, exist_ok=True)

env_db_url = (os.getenv("DATABASE_URL") or "").strip()
if env_db_url.startswith("postgres://"):
    database_url = env_db_url.replace("postgres://", "postgresql+psycopg://", 1)
elif env_db_url.startswith("postgresql://") and not env_db_url.startswith("postgresql+psycopg://"):
    database_url = env_db_url.replace("postgresql://", "postgresql+psycopg://", 1)
elif env_db_url.startswith("postgresql+psycopg://"):
    database_url = env_db_url
else:
    database_url = f"sqlite:///{db_file}"

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    price = db.Column(db.Float, nullable=False, default=0.0)
    category = db.Column(db.String(40), nullable=False)  # Hombre, Mujer, Niños
    sizes = db.Column(db.String(120), nullable=False, default="S,M,L,XL")
    colors = db.Column(db.String(120), nullable=False, default="Negro,Blanco,Gris")
    stock = db.Column(db.Integer, nullable=False, default=10)
    image_url = db.Column(db.Text, nullable=False, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "price": self.price,
            "category": self.category,
            "sizes": self.sizes,
            "colors": self.colors,
            "stock": self.stock,
            "image_url": self.image_url,
        }


class StoreConfig(db.Model):
    __tablename__ = "store_config"

    id = db.Column(db.Integer, primary_key=True)
    hero_image = db.Column(db.Text, nullable=False, default="")
    whatsapp_phone = db.Column(db.String(40), nullable=False, default="593999999999")


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_image(file_storage) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None

    cloud_name = (os.getenv("CLOUDINARY_CLOUD_NAME") or "").strip()
    api_key = (os.getenv("CLOUDINARY_API_KEY") or "").strip()
    api_secret = (os.getenv("CLOUDINARY_API_SECRET") or "").strip()

    if cloud_name and api_key and api_secret:
        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True,
        )
        file_storage.stream.seek(0)
        upload_result = cloudinary.uploader.upload(
            file_storage.stream,
            folder="tienda_demo",
        )
        return upload_result.get("secure_url")

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    safe_base = secure_filename(file_storage.filename.rsplit(".", 1)[0])[:40] or "img"
    unique_name = f"{safe_base}_{uuid.uuid4().hex[:10]}.{ext}"
    dest_path = uploads_dir / unique_name
    file_storage.stream.seek(0)
    file_storage.save(dest_path)
    return url_for("static", filename=f"uploads/{unique_name}")


def svg_data_uri(label: str, subtitle: str = "DEMO URBANA") -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="900" viewBox="0 0 900 900">'
        f'<rect width="900" height="900" fill="#141414"/>'
        f'<rect x="36" y="36" width="828" height="828" fill="none" stroke="#3a3a3a" stroke-width="2"/>'
        f'<text x="450" y="420" fill="#ffffff" font-family="Arial, sans-serif" font-size="34" font-weight="bold" text-anchor="middle">{label}</text>'
        f'<text x="450" y="470" fill="#a3a3a3" font-family="Arial, sans-serif" font-size="20" text-anchor="middle">{subtitle}</text>'
        f'</svg>'
    )
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def ensure_text_columns():
    if db.engine.dialect.name != "postgresql":
        return
    statements = [
        "ALTER TABLE store_config ALTER COLUMN hero_image TYPE TEXT",
        "ALTER TABLE products ALTER COLUMN image_url TYPE TEXT",
    ]
    for stmt in statements:
        try:
            db.session.execute(text(stmt))
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()


def seed_initial_data():
    ensure_text_columns()
    default_hero = svg_data_uri("COLECCION URBANA", "PORTADA DEMOSTRACION")

    config = StoreConfig.query.first()
    if config is None:
        config = StoreConfig(
            hero_image=default_hero,
            whatsapp_phone=app.config["DEFAULT_WHATSAPP"],
        )
        db.session.add(config)
    elif not config.hero_image or config.hero_image.startswith("/static/uploads/"):
        config.hero_image = default_hero

    if Product.query.count() == 0:
        sample_products = [
            Product(
                name="CAMISETA OVERSIZE PESADA",
                description="Algodón peinado de alto gramaje, caída estructurada y corte urbano limpio.",
                price=28.00,
                category="Hombre",
                sizes="S,M,L,XL",
                colors="Negro,Blanco,Gris",
                stock=12,
                image_url=svg_data_uri("CAMISETA OVERSIZE", "HOMBRE"),
            ),
            Product(
                name="HOODIE ARCHIVO MONOCROMO",
                description="Buzo con capucha sin cordones, hombros caídos y acabado minimalista.",
                price=49.00,
                category="Mujer",
                sizes="XS,S,M,L",
                colors="Gris,Negro",
                stock=8,
                image_url=svg_data_uri("HOODIE ARCHIVO", "MUJER"),
            ),
            Product(
                name="CHAQUETA BOMBER URBANA",
                description="Corte estructurado con cierre frontal, puños acanalados y estilo callejero.",
                price=64.00,
                category="Hombre",
                sizes="S,M,L,XL",
                colors="Negro,Gris",
                stock=5,
                image_url=svg_data_uri("CHAQUETA BOMBER", "HOMBRE"),
            ),
            Product(
                name="PANTALÓN CARGO STREET",
                description="Silueta relajada con bolsillos laterales amplios y ajuste cómodo para diario.",
                price=45.00,
                category="Mujer",
                sizes="XS,S,M,L",
                colors="Negro,Gris,Blanco",
                stock=9,
                image_url=svg_data_uri("PANTALON CARGO", "MUJER"),
            ),
            Product(
                name="SUDADERA CREWNECK CLÁSICA",
                description="Cuello redondo reforzado y felpa suave de peso medio para uso cotidiano.",
                price=38.00,
                category="Hombre",
                sizes="S,M,L,XL",
                colors="Blanco,Negro,Gris",
                stock=11,
                image_url=svg_data_uri("SUDADERA CREWNECK", "HOMBRE"),
            ),
            Product(
                name="CONJUNTO URBANO JUNIOR",
                description="Sudadera y pantalón jogger cómodos para uso diario con estética limpia.",
                price=34.00,
                category="Niños",
                sizes="6,8,10,12",
                colors="Blanco,Negro,Gris",
                stock=7,
                image_url=svg_data_uri("CONJUNTO JUNIOR", "NINOS"),
            ),
        ]
        db.session.add_all(sample_products)

    db.session.commit()


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "No autorizado"}), 401
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)

    return wrapper


with app.app_context():
    db.create_all()
    seed_initial_data()


@app.route("/")
def index():
    config = StoreConfig.query.first()
    products = Product.query.order_by(Product.id.desc()).all()
    return render_template("index.html", products=products, config=config)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_panel"))

    error = None
    if request.method == "POST":
        password = (request.form.get("password") or "").strip()
        if password == app.config["ADMIN_PASSWORD"]:
            session["is_admin"] = True
            return redirect(url_for("admin_panel"))
        error = "Contraseña incorrecta."

    return render_template("admin_login.html", error=error)


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin_panel():
    config = StoreConfig.query.first()
    products = Product.query.order_by(Product.id.desc()).all()
    return render_template("admin.html", products=products, config=config)


@app.route("/api/products", methods=["POST"])
@admin_required
def api_create_product():
    name = (request.form.get("name") or "").strip().upper()
    description = (request.form.get("description") or "").strip()
    category = (request.form.get("category") or "Hombre").strip()
    sizes = (request.form.get("sizes") or "S,M,L,XL").strip()
    colors = (request.form.get("colors") or "Negro,Blanco,Gris").strip()
    image_url = (request.form.get("image_url") or "").strip()

    try:
        price = max(0.0, float(request.form.get("price") or 0))
    except ValueError:
        price = 0.0

    try:
        stock = max(0, int(float(request.form.get("stock") or 0)))
    except ValueError:
        stock = 0

    if not name:
        return jsonify({"error": "El nombre es obligatorio."}), 400

    uploaded_url = save_uploaded_image(request.files.get("image_file"))
    final_image = uploaded_url or image_url

    product = Product(
        name=name,
        description=description,
        price=price,
        category=category,
        sizes=sizes,
        colors=colors,
        stock=stock,
        image_url=final_image,
    )
    db.session.add(product)
    db.session.commit()
    return jsonify({"product": product.to_dict()}), 201


@app.route("/api/products/<int:product_id>", methods=["PUT"])
@admin_required
def api_update_product(product_id):
    product = Product.query.get_or_404(product_id)

    name = (request.form.get("name") or product.name).strip().upper()
    description = (
        request.form.get("description")
        if request.form.get("description") is not None
        else product.description
    ).strip()
    category = (request.form.get("category") or product.category).strip()
    sizes = (request.form.get("sizes") or product.sizes).strip()
    colors = (request.form.get("colors") or product.colors).strip()

    if request.form.get("price") is not None and request.form.get("price") != "":
        try:
            product.price = max(0.0, float(request.form.get("price")))
        except ValueError:
            pass

    if request.form.get("stock") is not None and request.form.get("stock") != "":
        try:
            product.stock = max(0, int(float(request.form.get("stock"))))
        except ValueError:
            pass

    uploaded_url = save_uploaded_image(request.files.get("image_file"))
    if uploaded_url:
        product.image_url = uploaded_url
    elif request.form.get("image_url") is not None:
        product.image_url = (request.form.get("image_url") or "").strip()

    product.name = name
    product.description = description
    product.category = category
    product.sizes = sizes
    product.colors = colors

    db.session.commit()
    return jsonify({"product": product.to_dict()})


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
@admin_required
def api_delete_product(product_id):
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    return jsonify({"deleted": product_id})


@app.route("/api/config", methods=["POST"])
@admin_required
def api_update_config():
    config = StoreConfig.query.first()
    if config is None:
        config = StoreConfig()
        db.session.add(config)

    whatsapp_phone = (request.form.get("whatsapp_phone") or "").strip()
    if whatsapp_phone:
        config.whatsapp_phone = whatsapp_phone

    uploaded_hero = save_uploaded_image(request.files.get("hero_file"))
    if uploaded_hero:
        config.hero_image = uploaded_hero
    elif request.form.get("hero_image") is not None:
        config.hero_image = (request.form.get("hero_image") or "").strip()

    db.session.commit()
    return jsonify({
        "whatsapp_phone": config.whatsapp_phone,
        "hero_image": config.hero_image,
    })


@app.route("/health")
def health():
    return {
        "status": "ok",
        "products_count": Product.query.count(),
        "whatsapp_phone": StoreConfig.query.first().whatsapp_phone,
    }


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000)