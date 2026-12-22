from app.extensions import db
from app.models.base import TimestampMixin, utcnow, to_float, to_iso


class ItemCategory(db.Model):
    __tablename__ = "item_categories"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
        }


class Item(TimestampMixin, db.Model):
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)
    item_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    description = db.Column(db.Text)
    category_id = db.Column(db.Integer, db.ForeignKey("item_categories.id"), nullable=False, index=True)
    base_unit = db.Column(db.String(40), nullable=False, default="unit")
    pack_unit = db.Column(db.String(40), nullable=False, default="pack")
    pack_size = db.Column(db.Integer, nullable=False, default=1)
    moq = db.Column(db.Integer, nullable=False, default=1)
    standard_gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=12.00)
    reference_unit_cost = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    category = db.relationship("ItemCategory", lazy="joined")

    def to_dict(self, include_school_settings=False):
        data = {
            "id": self.id,
            "item_code": self.item_code,
            "name": self.name,
            "description": self.description,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else None,
            "category_code": self.category.code if self.category else None,
            "base_unit": self.base_unit,
            "pack_unit": self.pack_unit,
            "pack_size": self.pack_size,
            "moq": self.moq,
            "standard_gst_rate": to_float(self.standard_gst_rate),
            "reference_unit_cost": to_float(self.reference_unit_cost),
            "is_active": self.is_active,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_school_settings:
            data["school_settings"] = [s.to_dict() for s in self.school_settings]
        return data


class SchoolItemSetting(TimestampMixin, db.Model):
    __tablename__ = "school_item_settings"
    __table_args__ = (
        db.UniqueConstraint("school_id", "item_id", name="uq_school_item_setting"),
    )

    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    safety_stock = db.Column(db.Integer, nullable=False, default=10)
    minimum_level = db.Column(db.Integer, nullable=False, default=5)
    opening_balance = db.Column(db.Integer, nullable=False, default=0)

    school = db.relationship("School", lazy="joined")
    item = db.relationship("Item", backref=db.backref("school_settings", lazy="select"))

    def to_dict(self):
        return {
            "id": self.id,
            "school_id": self.school_id,
            "school_code": self.school.school_code if self.school else None,
            "school_name": self.school.name if self.school else None,
            "item_id": self.item_id,
            "safety_stock": self.safety_stock,
            "minimum_level": self.minimum_level,
            "opening_balance": self.opening_balance,
            "updated_at": to_iso(self.updated_at),
        }


class Supplier(TimestampMixin, db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)
    supplier_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    gstin = db.Column(db.String(20), unique=True, nullable=True, index=True)
    contact_person = db.Column(db.String(120))
    email = db.Column(db.String(150))
    phone = db.Column(db.String(40))
    address = db.Column(db.Text)
    payment_terms = db.Column(db.String(120), default="Net 30 Days")
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "supplier_code": self.supplier_code,
            "name": self.name,
            "gstin": self.gstin,
            "contact_person": self.contact_person,
            "email": self.email,
            "phone": self.phone,
            "address": self.address,
            "payment_terms": self.payment_terms,
            "is_active": self.is_active,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }


class SupplierItem(TimestampMixin, db.Model):
    __tablename__ = "supplier_items"
    __table_args__ = (
        db.UniqueConstraint("supplier_id", "item_id", name="uq_supplier_item"),
    )

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False, index=True)
    lead_time_days = db.Column(db.Integer, nullable=False, default=7)
    supplier_pack_size = db.Column(db.Integer, nullable=True)
    supplier_moq = db.Column(db.Integer, nullable=True)
    base_price_excl_gst = db.Column(db.Numeric(12, 2), nullable=False, default=0.00)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=12.00)
    is_preferred = db.Column(db.Boolean, default=False, nullable=False)

    supplier = db.relationship("Supplier", lazy="joined")
    item = db.relationship("Item", lazy="joined")

    def to_dict(self):
        excl = to_float(self.base_price_excl_gst) or 0.0
        gst = to_float(self.gst_rate) or 0.0
        return {
            "id": self.id,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.name if self.supplier else None,
            "supplier_code": self.supplier.supplier_code if self.supplier else None,
            "item_id": self.item_id,
            "item_code": self.item.item_code if self.item else None,
            "item_name": self.item.name if self.item else None,
            "lead_time_days": self.lead_time_days,
            "supplier_pack_size": self.supplier_pack_size or (self.item.pack_size if self.item else 1),
            "supplier_moq": self.supplier_moq or (self.item.moq if self.item else 1),
            "base_price_excl_gst": excl,
            "gst_rate": gst,
            "price_incl_gst": round(excl * (1 + gst / 100.0), 2),
            "is_preferred": self.is_preferred,
            "updated_at": to_iso(self.updated_at),
        }
