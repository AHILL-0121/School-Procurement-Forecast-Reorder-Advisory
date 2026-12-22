"""
Comprehensive realistic seed data generator for School Procurement Forecast & Reorder Advisory Workbench.

Meets ALL SRS v1.0 & prompt minimums:
- 3 schools
- 4 roles + demo users for every role
- 4 categories, 156 catalogue items (>=150)
- 10 suppliers (>=8) with valid-format synthetic GSTINs & supplier-item mappings
- 18 months of complete monthly usage for every school-item pair (8,424 records)
- School calendar events (terms, exams, holidays, vacations)
- Historical completed POs (with on-time & late delivery outcomes), open POs, pending >₹25,000 approval PO, and exact ₹25,000 PO
- 32 supplier quotation files on disk (20 digital PDFs via PyMuPDF + 12 scanned-style images via Pillow)
  including expired quotes, >15% price anomaly quotes, and arithmetic mismatch quotes
- Initial supplier evaluations, ML forecasts (15m train / 3m holdout), and reorder recommendations

Idempotent: skips reseeding if schools already exist unless --reset is passed.
"""
import json
import math
import random
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app
from app.extensions import db
from app.models.core import School, Role, User, SystemConfig
from app.models.catalogue import ItemCategory, Item, SchoolItemSetting, Supplier, SupplierItem
from app.models.inventory import InventoryMovement, MonthlyUsage, SchoolCalendar
from app.models.procurement import (
    PurchaseRequest,
    PurchaseRequestItem,
    Quotation,
    QuotationItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderApproval,
    GoodsReceipt,
    GoodsReceiptItem,
)
from app.services.supplier_service import evaluate_all_suppliers
from app.services.quotation_service import validate_quotation, compute_effective_base_price
from app.ml.forecasting import run_demand_forecasting, generate_reorder_recommendations
from app.utils.security import hash_password


def _add_months(d: date, months: int) -> date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    return date(y, m, 1)


def _generate_catalogue():
    """Generates 156 realistic school procurement items across 4 categories."""
    stationery = [
        ("A4 Paper Ream 70gsm", "500 sheets copier paper ream, A4 70gsm", "ream", "box", 5, 2, 12, 235),
        ("A4 Paper Ream 75gsm", "500 sheets executive copier paper, A4 75gsm", "ream", "box", 5, 2, 12, 265),
        ("A3 Paper Ream 80gsm", "500 sheets drawing/layout paper A3", "ream", "box", 5, 1, 12, 490),
        ("Legal Size Paper Ream", "500 sheets legal bond paper", "ream", "box", 5, 2, 12, 280),
        ("Ruled Notebook 172p", "Single line soft cover school notebook", "piece", "pack", 12, 24, 12, 42),
        ("Ruled Notebook 200p", "Hardbound long notebook for senior classes", "piece", "pack", 10, 20, 12, 68),
        ("Unruled Notebook 172p", "Plain pages science/drawing notebook", "piece", "pack", 12, 24, 12, 40),
        ("Graph Notebook 64p", "Millimeter graph pad notebook", "piece", "pack", 10, 20, 12, 32),
        ("Blue Ball Pen", "Standard 0.7mm smooth blue ballpoint pen", "piece", "pack", 50, 50, 18, 7),
        ("Black Ball Pen", "Standard 0.7mm black ballpoint pen", "piece", "pack", 50, 50, 18, 7),
        ("Red Ball Pen", "Teachers grading red ballpoint pen", "piece", "pack", 25, 25, 18, 8),
        ("Whiteboard Marker Blue", "Low-odor refillable whiteboard marker", "piece", "pack", 10, 20, 18, 28),
        ("Whiteboard Marker Black", "Low-odor refillable whiteboard marker", "piece", "pack", 10, 20, 18, 28),
        ("Whiteboard Marker Red", "Low-odor refillable whiteboard marker", "piece", "pack", 10, 10, 18, 28),
        ("Whiteboard Marker Green", "Low-odor refillable whiteboard marker", "piece", "pack", 10, 10, 18, 28),
        ("Permanent Marker Black", "Broad tip permanent marker", "piece", "pack", 10, 10, 18, 30),
        ("Whiteboard Ink Blue 15ml", "Refill ink bottle for whiteboard markers", "bottle", "pack", 6, 6, 18, 35),
        ("Whiteboard Ink Black 15ml", "Refill ink bottle for whiteboard markers", "bottle", "pack", 6, 6, 18, 35),
        ("Whiteboard Duster Magnetic", "Felt pad magnetic board duster", "piece", "pack", 6, 6, 18, 48),
        ("Dustless Chalk White", "Box of 100 calcium carbonate chalk sticks", "box", "pack", 10, 10, 12, 45),
        ("Dustless Chalk Assorted", "Box of 100 colored dustless chalks", "box", "pack", 10, 10, 12, 55),
        ("HB Graphite Pencil", "Standard wooden HB writing pencil", "piece", "pack", 10, 30, 12, 5),
        ("Eraser Dust-Free", "Non-toxic soft white eraser", "piece", "pack", 20, 20, 12, 4),
        ("Pencil Sharpener", "Single hole metal blade sharpener", "piece", "pack", 20, 20, 12, 5),
        ("Plastic Scale 30cm", "Transparent metric ruler 30cm", "piece", "pack", 10, 20, 12, 12),
        ("Geometry Box Standard", "Complete metal compass & divider box", "set", "pack", 5, 10, 12, 95),
        ("Stapler HD-10", "Compact office desk stapler", "piece", "pack", 5, 5, 18, 85),
        ("Stapler Heavy Duty", "Heavy duty exam sheet stapler", "piece", "unit", 1, 2, 18, 420),
        ("Staple Pins No. 10", "Box of 1000 staple pins", "box", "pack", 20, 20, 18, 12),
        ("Staple Pins 24/6", "Box of 1000 large staple pins", "box", "pack", 10, 10, 18, 22),
        ("Binder Clips 19mm", "Pack of 12 metal binder clips", "pack", "pack", 5, 10, 18, 28),
        ("Paper Clips U-Type", "Box of 100 steel paper clips", "box", "pack", 10, 10, 18, 18),
        ("Glue Stick 15g", "Washable craft glue stick", "piece", "pack", 10, 20, 18, 28),
        ("White Adhesive 500g", "PVA craft glue bottle", "bottle", "pack", 4, 4, 18, 135),
        ("Cello Tape 1 inch", "Transparent adhesive tape 40m roll", "roll", "pack", 6, 12, 18, 24),
        ("Brown Packing Tape 2 inch", "Heavy carton sealing tape 65m", "roll", "pack", 6, 6, 18, 48),
        ("Masking Tape 1 inch", "Paper masking tape for labs/charts", "roll", "pack", 6, 6, 18, 38),
        ("Chart Paper White", "Full imperial 22x28 chart sheet", "sheet", "pack", 25, 50, 12, 8),
        ("Chart Paper Colored", "Assorted pastel chart sheet", "sheet", "pack", 25, 50, 12, 10),
        ("File Folder L-Shape", "Clear A4 plastic sleeve folder", "piece", "pack", 20, 40, 18, 9),
        ("Box File Arch Lever", "Hardboard lever arch office file", "piece", "pack", 6, 6, 18, 115),
        ("Exam Answer Booklet 24p", "Ruled main answer sheet booklet", "piece", "pack", 50, 100, 12, 11),
        ("Exam Continuation Sheet", "Loose ruled 4-page supplement sheet", "pack", "pack", 10, 10, 12, 95),
        ("Brown Envelope A4", "Kraft paper exam envelope", "piece", "pack", 50, 50, 12, 6),
        ("Attendance Register", "Hardbound monthly class register", "piece", "pack", 5, 5, 12, 98),
        ("Sticky Notes 3x3", "Yellow self-adhesive memo pad", "pack", "pack", 6, 12, 18, 35),
        ("Scissors Medium 7 inch", "Stainless steel office scissors", "piece", "pack", 5, 5, 18, 65),
        ("Carbon Paper Blue", "Pack of 100 A4 carbon sheets", "pack", "pack", 2, 4, 18, 180),
        ("Laser Toner Cartridge 12A", "Compatible monochrome printer toner", "unit", "unit", 1, 2, 18, 780),
        ("Ink Refill Bottle Black", "Pigment inkjet printer ink 100ml", "bottle", "unit", 1, 4, 18, 290),
    ]

    lab = [
        ("Beaker 100ml Borosilicate", "Heat-resistant glass beaker with spout", "piece", "pack", 6, 6, 18, 92),
        ("Beaker 250ml Borosilicate", "Heat-resistant glass beaker with graduations", "piece", "pack", 6, 6, 18, 125),
        ("Beaker 500ml Borosilicate", "Heavy wall borosilicate glass beaker", "piece", "pack", 4, 4, 18, 185),
        ("Conical Flask 250ml", "Erlenmeyer borosilicate titration flask", "piece", "pack", 6, 6, 18, 145),
        ("Conical Flask 500ml", "Erlenmeyer glass flask", "piece", "pack", 4, 4, 18, 210),
        ("Test Tube 15x125mm", "Borosilicate rimmed glass test tube", "piece", "pack", 25, 25, 18, 14),
        ("Test Tube Stand Plastic", "12-slot polypropylene rack", "piece", "pack", 5, 5, 18, 85),
        ("Test Tube Holder", "Wooden handle brass clip holder", "piece", "pack", 10, 10, 18, 38),
        ("Measuring Cylinder 100ml", "Graduated glass cylinder hexagonal base", "piece", "pack", 4, 4, 18, 195),
        ("Burette 50ml Glass", "PTFE stopcock titration burette", "piece", "pack", 2, 4, 18, 390),
        ("Pipette 20ml Volumetric", "Class B bulb glass pipette", "piece", "pack", 5, 5, 18, 110),
        ("Glass Funnel 75mm", "Borosilicate filtration funnel", "piece", "pack", 6, 6, 18, 72),
        ("Petri Dish 90mm Glass", "Clear biology culture dish pair", "set", "pack", 10, 10, 18, 65),
        ("Microscope Slide Box", "Pack of 50 plain glass slides", "box", "pack", 5, 5, 18, 95),
        ("Cover Slips Square", "Box of 100 thin glass cover slips", "box", "pack", 10, 10, 18, 42),
        ("Litmus Paper Red", "Pack of 100 test strips", "pack", "pack", 10, 10, 18, 28),
        ("Litmus Paper Blue", "Pack of 100 test strips", "pack", "pack", 10, 10, 18, 28),
        ("Universal pH Indicator Paper", "Wide-range pH 1-14 strip booklet", "pack", "pack", 5, 10, 18, 95),
        ("Filter Paper Whatman No.1", "Box of 100 circles 125mm", "box", "pack", 5, 5, 18, 320),
        ("Nitrile Lab Gloves Medium", "Box of 100 powder-free gloves", "box", "pack", 5, 5, 12, 340),
        ("Nitrile Lab Gloves Large", "Box of 100 powder-free gloves", "box", "pack", 5, 5, 12, 340),
        ("Safety Goggles Clear", "Anti-fog chemical splash goggles", "piece", "pack", 10, 10, 18, 95),
        ("Lab Coat Cotton White", "Medium full-sleeve school lab coat", "piece", "pack", 5, 5, 12, 360),
        ("Distilled Water 5L", "Deionized laboratory grade water can", "can", "unit", 1, 4, 18, 130),
        ("Hydrochloric Acid 500ml", "AR grade HCl reagent bottle", "bottle", "unit", 1, 4, 18, 175),
        ("Sulfuric Acid 500ml", "LR grade H2SO4 reagent bottle", "bottle", "unit", 1, 4, 18, 195),
        ("Sodium Hydroxide Pellets 500g", "AR grade NaOH jar", "jar", "unit", 1, 4, 18, 240),
        ("Copper Sulphate 500g", "LR grade CuSO4 blue crystals", "jar", "unit", 1, 4, 18, 310),
        ("Phenolphthalein Indicator 125ml", "Titration indicator solution", "bottle", "unit", 1, 4, 18, 115),
        ("Methyl Orange Indicator 125ml", "Titration indicator solution", "bottle", "unit", 1, 4, 18, 110),
        ("Bunsen Burner Brass", "Standard school gas lab burner", "piece", "pack", 2, 4, 18, 285),
        ("Wire Gauze Asbestos-Free", "Ceramic center heating gauze", "piece", "pack", 10, 10, 18, 45),
        ("Tripod Stand Iron", "Three-legged burner stand", "piece", "pack", 4, 4, 18, 135),
        ("Lab Thermometer 110C", "Red alcohol glass thermometer", "piece", "pack", 5, 10, 18, 95),
        ("Watch Glass 100mm", "Concave glass evaporating cover", "piece", "pack", 10, 10, 18, 32),
        ("Dropper Glass with Teat", "Rubber bulb transfer dropper", "piece", "pack", 20, 20, 18, 12),
        ("Wash Bottle Plastic 500ml", "LDPE squeeze wash bottle", "piece", "pack", 5, 5, 18, 55),
        ("Spatula Stainless Steel", "Double-ended micro reagent spatula", "piece", "pack", 10, 10, 18, 42),
    ]

    cleaning = [
        ("White Phenyl 5L", "Pine disinfectant floor cleaner can", "can", "unit", 1, 6, 18, 165),
        ("Black Phenyl 5L", "Heavy-duty washroom disinfectant", "can", "unit", 1, 4, 18, 210),
        ("Toilet Cleaner Acid-Free 1L", "Thick liquid bowl cleaner", "bottle", "pack", 6, 6, 18, 118),
        ("Glass Cleaner Spray 500ml", "Streak-free surface & mirror cleaner", "bottle", "pack", 6, 6, 18, 82),
        ("Liquid Handwash 5L", "Antibacterial foaming soap refill", "can", "unit", 1, 4, 18, 390),
        ("Dishwashing Liquid 1L", "Canteen grease-cutting liquid", "bottle", "pack", 4, 4, 18, 145),
        ("Bleaching Powder 1kg", "Chlorine sanitation powder bag", "bag", "pack", 5, 5, 18, 55),
        ("Floor Mop Refill Cotton", "Twist loop heavy cotton mop head", "piece", "pack", 5, 5, 18, 115),
        ("Floor Mop with Steel Handle", "Complete wet mop assembly", "set", "pack", 4, 4, 18, 240),
        ("Soft Broom Grass", "Standard indoor sweeping broom", "piece", "pack", 6, 6, 18, 72),
        ("Hard Broom Coconut", "Outdoor courtyard sweeping broom", "piece", "pack", 6, 6, 18, 65),
        ("Toilet Brush with Holder", "Nylon bristle round toilet brush", "set", "pack", 5, 5, 18, 95),
        ("Microfiber Cloth Pack", "Pack of 5 lint-free dusting cloths", "pack", "pack", 4, 4, 18, 130),
        ("Sponge Scrubber Green", "Heavy-duty kitchen/lab scouring pad", "piece", "pack", 10, 10, 18, 18),
        ("Dustpan Plastic Long Handle", "Lobby clip-on dustpan", "piece", "pack", 4, 4, 18, 110),
        ("Garbage Bags Small 30pcs", "Biodegradable roll 19x21 inch", "roll", "pack", 10, 10, 18, 58),
        ("Garbage Bags Large 15pcs", "Heavy duty roll 30x37 inch", "roll", "pack", 10, 10, 18, 92),
        ("Room Freshener Spray 250ml", "Floral aerosol air freshener", "can", "pack", 6, 6, 18, 135),
        ("Urinal Cubes Pack", "Pack of 12 deodorizer tablets", "pack", "pack", 6, 6, 18, 110),
        ("Naphthalene Balls 500g", "Moth & odor repellent pack", "pack", "pack", 4, 4, 18, 98),
        ("Tissue Paper Roll", "2-ply soft jumbo washroom tissue", "roll", "pack", 12, 12, 12, 42),
        ("Paper Napkins 100s", "Single-ply dining hall napkins", "pack", "pack", 10, 10, 12, 48),
        ("Floor Wiper 18 inch", "Rubber blade long-handle wiper", "piece", "pack", 4, 4, 18, 145),
        ("Plastic Bucket 20L", "Reinforced cleaning utility bucket", "piece", "pack", 4, 4, 18, 225),
        ("Surface Disinfectant 5L", "Multi-surface benzalkonium solution", "can", "unit", 1, 4, 18, 460),
        ("Hand Sanitizer 5L", "70% alcohol gel refill can", "can", "unit", 1, 2, 18, 690),
        ("Scrub Brush Hand", "Hard nylon floor corner brush", "piece", "pack", 5, 5, 18, 52),
        ("Rubber Utility Gloves Pair", "Heavy waterproof housekeeping gloves", "pair", "pack", 6, 6, 12, 85),
        ("Cobweb Duster Extendable", "Telescopic ceiling broom", "piece", "unit", 1, 2, 18, 260),
        ("Liquid Floor Polish 5L", "Wax emulsion shine polish", "can", "unit", 1, 2, 18, 580),
        ("Detergent Powder 1kg", "General wash cleaning powder", "bag", "pack", 5, 5, 18, 88),
        ("Steel Wool Scourer", "Rust-free wire cleaning pad", "piece", "pack", 12, 12, 18, 16),
        ("Door Mat Coir", "Heavy entrance dust trap mat", "piece", "unit", 1, 3, 12, 340),
        ("Caution Wet Floor Sign", "Foldable yellow warning stand", "piece", "unit", 1, 2, 18, 410),
    ]

    sports = [
        ("Football Size 5 PU", "Hand-stitched match quality football", "piece", "pack", 2, 4, 12, 540),
        ("Basketball Size 7 Rubber", "Molded outdoor grip basketball", "piece", "pack", 2, 4, 12, 490),
        ("Volleyball Size 4 PU", "Soft-touch indoor/outdoor volleyball", "piece", "pack", 2, 4, 12, 510),
        ("Cricket Leather Ball Red", "Four-piece alum tanned match ball", "piece", "pack", 6, 6, 12, 380),
        ("Cricket Tennis Ball", "Heavy green rubber tennis ball", "piece", "pack", 12, 12, 12, 65),
        ("Cricket Bat Kashmir Willow", "Size SH school practice bat", "piece", "unit", 1, 2, 12, 1150),
        ("Cricket Stumps Set Wooden", "Full size 3 stumps with bails", "set", "unit", 1, 2, 12, 680),
        ("Badminton Shuttle Feather", "Tube of 12 match feather shuttles", "tube", "pack", 5, 5, 12, 720),
        ("Badminton Shuttle Nylon", "Tube of 6 durable nylon shuttles", "tube", "pack", 5, 5, 12, 410),
        ("Badminton Racket Aluminum", "Standard tension school racket", "piece", "pack", 4, 4, 12, 390),
        ("Table Tennis Ball 3-Star", "Box of 6 orange ABS TT balls", "box", "pack", 5, 5, 12, 145),
        ("Table Tennis Racket", "Rubberized practice paddle", "piece", "pack", 4, 4, 12, 260),
        ("Skipping Rope Nylon", "Adjustable handle fitness jump rope", "piece", "pack", 6, 6, 12, 85),
        ("Training Cones 9 inch", "Set of 10 hi-vis drill cones", "set", "unit", 1, 4, 12, 280),
        ("Stopwatch Digital", "Water-resistant split timer", "piece", "pack", 2, 2, 18, 320),
        ("Referees Whistle Metal", "Loud pea whistle with lanyard", "piece", "pack", 5, 5, 18, 65),
        ("Air Pump Double Action", "Ball inflator pump with needles", "piece", "pack", 2, 2, 18, 195),
        ("Inflating Needle Pack", "Pack of 5 steel ball needles", "pack", "pack", 4, 4, 18, 45),
        ("Hula Hoop Plastic", "75cm PE exercise ring", "piece", "pack", 5, 5, 12, 130),
        ("Bibs Practice Mesh", "Reversible team vest bib", "piece", "pack", 10, 10, 12, 110),
        ("Chess Set Magnetic", "Foldable board with plastic pieces", "set", "pack", 4, 4, 12, 280),
        ("Carrom Board 32 inch", "Plywood school recreation board", "piece", "unit", 1, 2, 12, 1650),
        ("Carrom Coins & Striker", "Acrylic coin set with powder", "set", "pack", 4, 4, 12, 185),
        ("Yoga Mat 6mm EVA", "Anti-slip exercise mat", "piece", "pack", 4, 4, 12, 420),
        ("First Aid Bandage Roll", "Elastic crepe bandage 10cm", "roll", "pack", 6, 6, 12, 55),
        ("Instant Cold Pack", "Single-use sports injury ice pack", "piece", "pack", 10, 10, 12, 42),
        ("Goal Net Football Pair", "HDPE knotted replacement net", "pair", "unit", 1, 1, 12, 1850),
        ("Basketball Ring Net", "Nylon braided hoop net", "piece", "pack", 4, 4, 12, 140),
        ("Shot Put 4kg Iron", "Standard school athletics shot", "piece", "unit", 1, 2, 12, 620),
        ("Relay Baton Aluminum", "Set of 4 anodized batons", "set", "pack", 2, 2, 12, 290),
        ("Measuring Tape 30m", "Fiberglass athletics field tape", "piece", "unit", 1, 2, 18, 380),
        ("Tug of War Rope 20m", "Braided cotton field day rope", "piece", "unit", 1, 1, 12, 1750),
        ("Marker Lime Powder 25kg", "Ground boundary marking bag", "bag", "unit", 1, 3, 5, 290),
        ("Volleyball Net Cotton", "Standard tournament mesh net", "piece", "unit", 1, 2, 12, 740),
    ]

    return {
        "STN": ("Stationery", "Classroom, office, and examination stationery", stationery),
        "LAB": ("Laboratory Supplies", "Physics, chemistry, and biology consumables", lab),
        "CLN": ("Cleaning Materials", "Housekeeping, washroom, and sanitation supplies", cleaning),
        "SPT": ("Sports Equipment", "Outdoor, indoor, and physical education items", sports),
    }


def _create_digital_pdf(path: Path, header: dict, lines: list):
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 50
    page.insert_text((45, y), "SUPPLIER QUOTATION", fontsize=16, fontname="helv")
    y += 26
    for k, v in (
        ("Supplier", header["supplier_name"]),
        ("Quotation No", header["quotation_number"]),
        ("Quotation Date", header["quotation_date"].isoformat()),
        ("Valid Until", header["validity_date"].isoformat()),
        ("Delivery Terms", header["delivery_terms"]),
    ):
        page.insert_text((45, y), f"{k}: {v}", fontsize=10, fontname="helv")
        y += 16
    y += 14
    page.insert_text((45, y), "Description | Unit | Qty | Unit Price | GST | Total", fontsize=9, fontname="helv")
    y += 14
    page.draw_line((45, y - 6), (550, y - 6))
    for ln in lines:
        row_txt = (
            f"{ln['raw_description']} | {ln['unit']} | {ln['quantity']} | "
            f"{ln['unit_price']:.2f} | {ln['gst_rate']:.0f}% | {ln['line_total']:.2f}"
        )
        page.insert_text((45, y), row_txt, fontsize=9, fontname="helv")
        y += 18
    grand = sum(ln["line_total"] for ln in lines)
    y += 12
    page.draw_line((45, y - 8), (550, y - 8))
    page.insert_text((45, y + 6), f"Grand Total (INR): {grand:.2f}", fontsize=11, fontname="helv")
    doc.save(str(path))
    doc.close()


def _create_scanned_image(path: Path, header: dict, lines: list, rng: random.Random):
    img = Image.new("RGB", (1240, 1600), (247, 245, 240))
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("arial.ttf", 36)
        font_body = ImageFont.truetype("arial.ttf", 22)
        font_sm = ImageFont.truetype("arial.ttf", 19)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = font_title
        font_sm = font_title

    y = 80
    draw.text((70, y), "SCANNED SUPPLIER QUOTATION", fill=(25, 30, 45), font=font_title)
    y += 65
    for k, v in (
        ("Supplier", header["supplier_name"]),
        ("Quotation No", header["quotation_number"]),
        ("Quotation Date", header["quotation_date"].isoformat()),
        ("Valid Until", header["validity_date"].isoformat()),
        ("Delivery Terms", header["delivery_terms"]),
    ):
        draw.text((70, y), f"{k}: {v}", fill=(35, 35, 40), font=font_body)
        y += 38

    y += 28
    draw.line((70, y, 1170, y), fill=(80, 80, 85), width=2)
    y += 16
    draw.text((70, y), "Description | Unit | Qty | Unit Price | GST | Total", fill=(20, 25, 35), font=font_sm)
    y += 34
    draw.line((70, y, 1170, y), fill=(80, 80, 85), width=1)
    y += 18
    for ln in lines:
        row = f"{ln['raw_description']} | {ln['unit']} | {ln['quantity']} | Rs.{ln['unit_price']:.2f} | {ln['gst_rate']:.0f}% | Rs.{ln['line_total']:.2f}"
        draw.text((70, y), row, fill=(40, 40, 45), font=font_sm)
        y += 36
    grand = sum(ln["line_total"] for ln in lines)
    y += 24
    draw.line((70, y, 1170, y), fill=(60, 60, 65), width=2)
    y += 20
    draw.text((70, y), f"Grand Total (INR): Rs.{grand:.2f}", fill=(20, 25, 40), font=font_body)

    # Simulate slight scan tilt + paper blur
    img = img.rotate(rng.uniform(-1.3, 1.3), fillcolor=(238, 236, 230))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.45))
    img.save(str(path), quality=86)


def seed_database(reset: bool = False):
    app = create_app()
    with app.app_context():
        if reset:
            db.drop_all()
        db.create_all()

        if School.query.count() > 0 and not reset:
            print("Database already seeded. Use --reset to recreate.")
            return

        rng = random.Random(202612)
        today = date.today()
        print("1. Seeding roles, schools, demo users, system config...")

        role_defs = [
            ("purchase_officer", "Purchase Officer", "All-school procurement operations, quotations, AI advisories, and POs"),
            ("store_keeper", "Store Keeper", "School-scoped inventory ledger, stock movements, and goods receiving"),
            ("principal", "Principal", "School-scoped reporting and approval of POs strictly above INR 25,000"),
            ("admin", "Admin", "System-wide administration, user management, and configuration"),
        ]
        roles = {}
        for rname, dname, desc in role_defs:
            r = Role(name=rname, display_name=dname, description=desc)
            db.session.add(r)
            roles[rname] = r
        db.session.flush()

        school_defs = [
            ("SCH-01", "Vidya Mandir Senior Secondary", "14MG Road, Sector 4", "Pune", "office@vidyamandir.example.edu", "+91-20-5550101", 1420),
            ("SCH-02", "Greenfield Public School", "88 Lake View Avenue", "Bengaluru", "admin@greenfield.example.edu", "+91-80-5550202", 1180),
            ("SCH-03", "Riverside Academy", "22 Riverfront Park", "Hyderabad", "desk@riverside.example.edu", "+91-40-5550303", 960),
        ]
        schools = []
        for code, name, addr, city, email, phone, students in school_defs:
            s = School(
                school_code=code, name=name, address=addr, city=city,
                contact_email=email, contact_phone=phone, student_count=students,
            )
            db.session.add(s)
            schools.append(s)
        db.session.flush()

        # Clearly documented development-only synthetic demo credentials
        demo_users = [
            ("admin", "admin@procurement.local", "System Administrator", "admin123", "admin", None),
            ("officer", "officer@procurement.local", "Priya Nair (Purchase Officer)", "officer123", "purchase_officer", None),
            ("keeper1", "keeper1@procurement.local", "Ramesh Verma (Store Keeper)", "keeper123", "store_keeper", schools[0].id),
            ("keeper2", "keeper2@procurement.local", "Meena Iyer (Store Keeper)", "keeper123", "store_keeper", schools[1].id),
            ("keeper3", "keeper3@procurement.local", "Arjun Das (Store Keeper)", "keeper123", "store_keeper", schools[2].id),
            ("principal1", "principal1@procurement.local", "Dr. Kavita Rao (Principal)", "principal123", "principal", schools[0].id),
            ("principal2", "principal2@procurement.local", "Dr. Suresh Menon (Principal)", "principal123", "principal", schools[1].id),
            ("principal3", "principal3@procurement.local", "Dr. Anjali Sen (Principal)", "principal123", "principal", schools[2].id),
        ]
        users = {}
        for uname, email, fname, pw, rkey, sid in demo_users:
            u = User(
                username=uname,
                email=email,
                full_name=fname,
                password_hash=hash_password(pw),
                role_id=roles[rkey].id,
                assigned_school_id=sid,
                is_active=True,
            )
            db.session.add(u)
            users[uname] = u
        db.session.flush()

        for ck, cv, cd in [
            ("po_approval_threshold", "25000", "Strict greater-than INR threshold requiring Principal approval"),
            ("price_variance_warning_pct", "15", "Percentage threshold above reference price to flag quotation"),
            ("shortage_warning_buffer_days", "7", "Buffer days added to supplier lead time for shortage warnings"),
            ("currency", "INR", "System display and accounting currency"),
        ]:
            db.session.add(SystemConfig(config_key=ck, config_value=cv, description=cd, updated_by=users["admin"].id))

        print("2. Seeding 4 categories and 156 catalogue items...")
        cat_data = _generate_catalogue()
        categories = {}
        items = []
        for code, (cname, cdesc, item_list) in cat_data.items():
            cat = ItemCategory(code=code, name=cname, description=cdesc)
            db.session.add(cat)
            db.session.flush()
            categories[code] = cat
            for idx, (iname, idesc, b_unit, p_unit, p_size, moq, gst, ref_cost) in enumerate(item_list, start=1):
                it = Item(
                    item_code=f"{code}-{idx:03d}",
                    name=iname,
                    description=idesc,
                    category_id=cat.id,
                    base_unit=b_unit,
                    pack_unit=p_unit,
                    pack_size=p_size,
                    moq=moq,
                    standard_gst_rate=Decimal(str(gst)),
                    reference_unit_cost=Decimal(str(ref_cost)),
                    is_active=True,
                )
                db.session.add(it)
                items.append((code, it))
        db.session.flush()
        print(f"   -> Created {len(items)} items.")

        print("3. Seeding 10 suppliers and supplier-item mappings...")
        supplier_defs = [
            ("SUP-01", "Apex School Stationers", "27AABCA1234F1Z5", "Rajesh Kulkarni", "sales@apexstationers.example", "+91-20-4001100", "Pune", "Net 30 Days", 5, 0.94, 1.03, ["STN"]),
            ("SUP-02", "Budget Paper & Print Co", "29AABCB2345G1Z2", "Vinod Shetty", "quotes@budgetpaper.example", "+91-80-4002200", "Bengaluru", "Net 15 Days", 11, 0.72, 0.95, ["STN"]),
            ("SUP-03", "Scholar Craft Supplies", "36AABCS3456H1Z8", "Neha Reddy", "orders@scholarcraft.example", "+91-40-4003300", "Hyderabad", "Net 30 Days", 7, 0.88, 1.00, ["STN", "SPT"]),
            ("SUP-04", "Borosil Lab Distributors", "27AABCB4567J1Z1", "Dr. Amit Shah", "lab@borosildist.example", "+91-22-4004400", "Mumbai", "Net 30 Days", 6, 0.93, 1.02, ["LAB"]),
            ("SUP-05", "ChemTech Scientifics", "29AABCC5678K1Z9", "Deepak Nair", "desk@chemtech.example", "+91-80-4005500", "Bengaluru", "Net 45 Days", 13, 0.68, 0.94, ["LAB"]),
            ("SUP-06", "CleanCare Institutional", "27AABCC6789L1Z4", "Sunita Joshi", "orders@cleancare.example", "+91-20-4006600", "Pune", "Net 30 Days", 4, 0.95, 1.01, ["CLN"]),
            ("SUP-07", "HygieneMax Bulk Traders", "36AABCH7890M1Z7", "Kiran Kumar", "sales@hygienemax.example", "+91-40-4007700", "Hyderabad", "Net 15 Days", 10, 0.76, 0.96, ["CLN", "STN"]),
            ("SUP-08", "Victory Sports Gear", "29AABCV8901N1Z3", "Vikram Singh", "info@victorysports.example", "+91-80-4008800", "Bengaluru", "Net 30 Days", 6, 0.91, 1.01, ["SPT"]),
            ("SUP-09", "National Athletics Mart", "27AABCN9012P1Z6", "Sanjay Deshmukh", "mart@natathletics.example", "+91-20-4009900", "Pune", "Net 30 Days", 12, 0.71, 0.93, ["SPT", "CLN"]),
            ("SUP-10", "OmniEdu Central Traders", "36AABCO0123Q1Z1", "Farhan Ali", "central@omniedu.example", "+91-40-4010000", "Hyderabad", "Net 30 Days", 8, 0.86, 1.04, ["STN", "LAB", "CLN", "SPT"]),
        ]
        suppliers = []
        sup_meta = {}
        for code, name, gstin, cp, em, ph, city, terms, lead, rel, p_mult, cats_list in supplier_defs:
            sp = Supplier(
                supplier_code=code, name=name, gstin=gstin, contact_person=cp,
                email=em, phone=ph, address=f"Industrial Estate, {city}", payment_terms=terms,
            )
            db.session.add(sp)
            db.session.flush()
            suppliers.append(sp)
            sup_meta[sp.id] = {"lead": lead, "reliability": rel, "price_mult": p_mult, "cats": cats_list}

        supplier_items_map = {}
        for c_code, item in items:
            eligible = [sp for sp in suppliers if c_code in sup_meta[sp.id]["cats"]]
            for idx_s, sp in enumerate(eligible):
                meta = sup_meta[sp.id]
                mult = meta["price_mult"] * rng.uniform(0.97, 1.04)
                price = (Decimal(str(float(item.reference_unit_cost) * mult))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                lt = max(2, meta["lead"] + rng.randint(-1, 2))
                si = SupplierItem(
                    supplier_id=sp.id,
                    item_id=item.id,
                    lead_time_days=lt,
                    supplier_pack_size=item.pack_size,
                    supplier_moq=item.moq,
                    base_price_excl_gst=price,
                    gst_rate=item.standard_gst_rate,
                    is_preferred=(idx_s == 0),
                )
                db.session.add(si)
                supplier_items_map[(sp.id, item.id)] = si
        db.session.flush()

        print("4. Seeding school calendar events...")
        cal_start_month = _add_months(date(today.year, today.month, 1), -18)
        cal_events = [
            # 2025 academic year + 2026 + early 2027
            (None, "Term 1 Opening & Books Distribution", "term", date(2025, 6, 1), date(2025, 6, 20), 1.35),
            (None, "Mid-Term Unit Tests", "exam", date(2025, 8, 10), date(2025, 8, 22), 1.25),
            (None, "Half-Yearly Examinations", "exam", date(2025, 10, 5), date(2025, 10, 20), 1.35),
            (None, "Diwali Festival Vacation", "vacation", date(2025, 10, 22), date(2025, 11, 5), 0.55),
            (None, "Winter Break", "vacation", date(2025, 12, 23), date(2026, 1, 4), 0.60),
            (None, "Annual Board & Final Exams", "exam", date(2026, 2, 15), date(2026, 3, 22), 1.45),
            (None, "Summer Vacation", "vacation", date(2026, 4, 15), date(2026, 5, 31), 0.35),
            (None, "Term 1 Opening (AY 2026-27)", "term", date(2026, 6, 1), date(2026, 6, 21), 1.38),
            (None, "Independence Day Holiday", "holiday", date(2026, 8, 15), date(2026, 8, 15), 0.90),
            (None, "Half-Yearly Examinations 2026", "exam", date(2026, 9, 15), date(2026, 10, 20), 1.38),
            (None, "Autumn / Festival Vacation", "vacation", date(2026, 10, 24), date(2026, 11, 2), 0.55),
            (None, "Winter Term Start & Sports Meet", "term", date(2026, 11, 3), date(2026, 11, 25), 1.20),
            (None, "Pre-Board Exams", "exam", date(2027, 1, 10), date(2027, 1, 25), 1.40),
            (None, "Annual Final Examinations 2027", "exam", date(2027, 2, 18), date(2027, 3, 25), 1.45),
            (schools[0].id, "Vidya Mandir Foundation Day", "holiday", date(2026, 7, 12), date(2026, 7, 14), 0.85),
            (schools[1].id, "Greenfield Science Exhibition", "term", date(2026, 11, 10), date(2026, 11, 18), 1.30),
            (schools[2].id, "Riverside Inter-School Tournament", "term", date(2027, 1, 5), date(2027, 1, 12), 1.28),
        ]
        for sid, ename, etype, sd, ed, dfac in cal_events:
            db.session.add(SchoolCalendar(
                school_id=sid, event_name=ename, event_type=etype,
                start_date=sd, end_date=ed, demand_factor=Decimal(str(dfac)),
            ))
        db.session.flush()

        print("5. Seeding 18 months of usage history (8,424 rows) & inventory ledger...")
        # End month = previous calendar month so next 3 months start at current month!
        first_usage_month = _add_months(date(today.year, today.month, 1), -18)
        usage_months = [_add_months(first_usage_month, k) for k in range(18)]

        school_scale = {schools[0].id: 1.25, schools[1].id: 1.0, schools[2].id: 0.82}
        cat_base_range = {
            "STN": (18, 95),
            "LAB": (6, 30),
            "CLN": (10, 48),
            "SPT": (3, 18),
        }

        usage_objs = []
        avg_monthly_map = {}
        for school in schools:
            sc_mult = school_scale[school.id]
            for c_code, item in items:
                low_b, high_b = cat_base_range[c_code]
                base = rng.uniform(low_b, high_b) * sc_mult
                avg_monthly_map[(school.id, item.id)] = base
                for m_idx, um in enumerate(usage_months):
                    # Calendar-aware demand multipliers
                    cal_mult = 1.0
                    if um.month in (4, 5):
                        cal_mult = 0.40  # Summer vacation dip
                    elif um.month == 6:
                        cal_mult = 1.38 if c_code in ("STN", "SPT") else 1.15  # Term opening
                    elif um.month in (9, 10, 2, 3):
                        cal_mult = 1.35 if c_code == "STN" else (1.18 if c_code == "LAB" else 1.05)  # Exam surge
                    elif um.month == 12:
                        cal_mult = 0.72  # Winter break
                    elif um.month == 11 and c_code == "SPT":
                        cal_mult = 1.28  # Sports season
                    elif um.month == 7 and c_code == "CLN":
                        cal_mult = 1.25  # Monsoon cleaning surge

                    # Slight positive academic growth + realistic noise
                    trend = 1.0 + 0.004 * m_idx
                    noise = rng.uniform(0.86, 1.14)
                    qty = max(1, round(base * cal_mult * trend * noise))
                    usage_objs.append(MonthlyUsage(
                        school_id=school.id,
                        item_id=item.id,
                        usage_month=um,
                        quantity_used=Decimal(str(qty)),
                        source="seed_history",
                    ))

        db.session.bulk_save_objects(usage_objs)
        db.session.flush()
        print(f"   -> Created {len(usage_objs)} monthly usage records.")

        # School item settings + initial inventory movements (make ~18% of pairs intentionally low-stock or near shortage!)
        keeper_for_school = {
            schools[0].id: users["keeper1"].id,
            schools[1].id: users["keeper2"].id,
            schools[2].id: users["keeper3"].id,
        }
        for school in schools:
            for c_code, item in items:
                base_m = avg_monthly_map[(school.id, item.id)]
                safety_stock = max(item.moq, int(round(base_m * 0.55)))
                min_lvl = max(1, int(round(safety_stock * 0.5)))

                r_roll = rng.random()
                if r_roll < 0.12:
                    # Below safety stock -> urgent critical reorder alert
                    opening = max(2, int(round(safety_stock * rng.uniform(0.25, 0.75))))
                elif r_roll < 0.24:
                    # Slightly above safety stock -> upcoming predicted shortage
                    opening = max(4, int(round(safety_stock * rng.uniform(1.02, 1.32))))
                else:
                    # Healthy stock
                    opening = max(safety_stock + 5, int(round(base_m * rng.uniform(1.4, 2.8))))

                db.session.add(SchoolItemSetting(
                    school_id=school.id,
                    item_id=item.id,
                    safety_stock=safety_stock,
                    minimum_level=min_lvl,
                    opening_balance=opening,
                ))
        db.session.flush()

        # Add a sample of recent realistic stock movements (issued/received/adjusted)
        mov_objs = []
        for school in schools:
            for c_code, item in items[:25]:
                mov_objs.append(InventoryMovement(
                    school_id=school.id,
                    item_id=item.id,
                    movement_type="received",
                    signed_quantity=max(5, item.pack_size * 2),
                    unit_cost=item.reference_unit_cost,
                    reference_type="opening_replenishment",
                    reference_code="REF-INIT",
                    reason="Routine term replenishment",
                    performed_by=keeper_for_school[school.id],
                    movement_date=datetime.now(timezone.utc) - timedelta(days=rng.randint(10, 35)),
                ))
                mov_objs.append(InventoryMovement(
                    school_id=school.id,
                    item_id=item.id,
                    movement_type="issued",
                    signed_quantity=-max(2, item.pack_size),
                    unit_cost=item.reference_unit_cost,
                    reference_type="department_issue",
                    reference_code="ISS-TERM",
                    reason="Issued to classroom/lab store",
                    performed_by=keeper_for_school[school.id],
                    movement_date=datetime.now(timezone.utc) - timedelta(days=rng.randint(1, 9)),
                ))
        db.session.bulk_save_objects(mov_objs)
        db.session.flush()

        print("6. Seeding historical & active Purchase Orders + Goods Receipts...")
        items_by_cat = {"STN": [], "LAB": [], "CLN": [], "SPT": []}
        for c_code, it in items:
            items_by_cat[c_code].append(it)

        # 54 completed historical POs spanning last 15 months across all 3 schools & 10 suppliers
        po_seq = 1
        for m_back in range(14, 0, -1):
            base_d = _add_months(today, -m_back)
            for school in schools:
                sp = suppliers[(po_seq + m_back) % len(suppliers)]
                meta = sup_meta[sp.id]
                eligible_cats = meta["cats"]
                cat_pick = rng.choice(eligible_cats)
                picked_items = rng.sample(items_by_cat[cat_pick], k=min(3, len(items_by_cat[cat_pick])))

                o_date = date(base_d.year, base_d.month, min(20, rng.randint(3, 18)))
                lead = meta["lead"]
                prom_date = o_date + timedelta(days=lead)
                is_on_time = rng.random() < meta["reliability"]
                actual_date = prom_date - timedelta(days=rng.randint(0, 2)) if is_on_time else prom_date + timedelta(days=rng.randint(2, 7))

                po = PurchaseOrder(
                    po_number=f"PO-{o_date.strftime('%Y%m')}-{po_seq:04d}",
                    school_id=school.id,
                    supplier_id=sp.id,
                    status="closed" if m_back >= 2 else "received",
                    order_date=o_date,
                    promised_delivery_date=prom_date,
                    actual_completion_date=actual_date,
                    other_charges=Decimal("0.00"),
                    notes="Historical procurement order",
                    created_by=users["officer"].id,
                )
                db.session.add(po)
                db.session.flush()

                sub = Decimal("0.00")
                gst_t = Decimal("0.00")
                grn = GoodsReceipt(
                    grn_number=f"GRN-{actual_date.strftime('%Y%m%d')}-{po_seq:04d}",
                    purchase_order_id=po.id,
                    school_id=school.id,
                    receipt_date=actual_date,
                    delivery_note_ref=f"DN-{po_seq:04d}",
                    notes="Full delivery recorded",
                    received_by=keeper_for_school[school.id],
                )
                db.session.add(grn)
                db.session.flush()

                for it in picked_items:
                    si = supplier_items_map.get((sp.id, it.id))
                    uprice = si.base_price_excl_gst if si else it.reference_unit_cost
                    gst_r = si.gst_rate if si else it.standard_gst_rate
                    qty = max(it.moq, it.pack_size * rng.randint(3, 10))
                    l_sub = (Decimal(qty) * uprice).quantize(Decimal("0.01"))
                    l_gst = (l_sub * gst_r / Decimal("100")).quantize(Decimal("0.01"))
                    poi = PurchaseOrderItem(
                        purchase_order_id=po.id,
                        item_id=it.id,
                        ordered_qty=qty,
                        received_qty=qty,
                        unit_price=uprice,
                        gst_rate=gst_r,
                        line_subtotal=l_sub,
                        line_gst=l_gst,
                        line_total=l_sub + l_gst,
                    )
                    db.session.add(poi)
                    db.session.flush()
                    db.session.add(GoodsReceiptItem(
                        goods_receipt_id=grn.id,
                        purchase_order_item_id=poi.id,
                        item_id=it.id,
                        accepted_qty=qty,
                        rejected_qty=0,
                    ))
                    sub += l_sub
                    gst_t += l_gst

                po.subtotal = sub
                po.gst_total = gst_t
                po.grand_total = sub + gst_t
                po.requires_principal_approval = po.grand_total > Decimal("25000")
                if po.requires_principal_approval:
                    po.is_principal_approved = True
                    p_user = users[f"principal{schools.index(school)+1}"]
                    db.session.add(PurchaseOrderApproval(
                        purchase_order_id=po.id,
                        approver_id=p_user.id,
                        decision="approved",
                        comments="Approved within term budget",
                        decided_at=datetime.combine(o_date, datetime.min.time(), tzinfo=timezone.utc),
                    ))
                po_seq += 1

        # Add 1 Sent PO ready for Goods Receiving test (100 units), 1 Partly Received PO (40 of 100),
        # 1 Draft PO > ₹25,000 awaiting Principal approval, 1 Draft PO == ₹25,000 exact!
        sample_paper = items_by_cat["STN"][0]
        # Sent PO (100 units)
        po_sent = PurchaseOrder(
            po_number="PO-LIVE-0001",
            school_id=schools[0].id,
            supplier_id=suppliers[0].id,
            status="sent",
            order_date=today - timedelta(days=3),
            promised_delivery_date=today + timedelta(days=4),
            subtotal=Decimal("23500.00"),
            gst_total=Decimal("2820.00"),
            other_charges=Decimal("0.00"),
            grand_total=Decimal("26320.00"),
            requires_principal_approval=True,
            is_principal_approved=True,
            notes="Ready for delivery receipt by Store Keeper",
            created_by=users["officer"].id,
        )
        db.session.add(po_sent)
        db.session.flush()
        db.session.add(PurchaseOrderItem(
            purchase_order_id=po_sent.id, item_id=sample_paper.id,
            ordered_qty=100, received_qty=0, unit_price=Decimal("235.00"), gst_rate=Decimal("12.00"),
            line_subtotal=Decimal("23500.00"), line_gst=Decimal("2820.00"), line_total=Decimal("26320.00"),
        ))
        db.session.add(PurchaseOrderApproval(
            purchase_order_id=po_sent.id, approver_id=users["principal1"].id,
            decision="approved", comments="Approved for exam paper stock-up",
        ))

        # Partly received PO (40 of 100)
        po_part = PurchaseOrder(
            po_number="PO-LIVE-0002",
            school_id=schools[1].id,
            supplier_id=suppliers[3].id,
            status="partly_received",
            order_date=today - timedelta(days=8),
            promised_delivery_date=today + timedelta(days=2),
            subtotal=Decimal("9200.00"),
            gst_total=Decimal("1656.00"),
            other_charges=Decimal("0.00"),
            grand_total=Decimal("10856.00"),
            requires_principal_approval=False,
            is_principal_approved=False,
            notes="Partial lab glassware order — 40 received, 60 pending",
            created_by=users["officer"].id,
        )
        db.session.add(po_part)
        db.session.flush()
        poi_part = PurchaseOrderItem(
            purchase_order_id=po_part.id, item_id=items_by_cat["LAB"][0].id,
            ordered_qty=100, received_qty=40, unit_price=Decimal("92.00"), gst_rate=Decimal("18.00"),
            line_subtotal=Decimal("9200.00"), line_gst=Decimal("1656.00"), line_total=Decimal("10856.00"),
        )
        db.session.add(poi_part)

        # Pending Principal Approval PO (> ₹25,000) for Vidya Mandir
        po_pending = PurchaseOrder(
            po_number="PO-PEND-0001",
            school_id=schools[0].id,
            supplier_id=suppliers[0].id,
            status="draft",
            order_date=today,
            promised_delivery_date=today + timedelta(days=6),
            subtotal=Decimal("28200.00"),
            gst_total=Decimal("3384.00"),
            other_charges=Decimal("0.00"),
            grand_total=Decimal("31584.00"),
            requires_principal_approval=True,
            is_principal_approved=False,
            notes="Awaiting Principal approval (exceeds ₹25,000 threshold)",
            created_by=users["officer"].id,
        )
        db.session.add(po_pending)
        db.session.flush()
        db.session.add(PurchaseOrderItem(
            purchase_order_id=po_pending.id, item_id=sample_paper.id,
            ordered_qty=120, received_qty=0, unit_price=Decimal("235.00"), gst_rate=Decimal("12.00"),
            line_subtotal=Decimal("28200.00"), line_gst=Decimal("3384.00"), line_total=Decimal("31584.00"),
        ))

        # Exact ₹25,000 boundary PO (must NOT trigger principal approval!)
        po_exact = PurchaseOrder(
            po_number="PO-EXACT-25000",
            school_id=schools[0].id,
            supplier_id=suppliers[7].id,
            status="draft",
            order_date=today,
            promised_delivery_date=today + timedelta(days=6),
            subtotal=Decimal("25000.00"),
            gst_total=Decimal("0.00"),
            other_charges=Decimal("0.00"),
            grand_total=Decimal("25000.00"),
            requires_principal_approval=False,
            is_principal_approved=False,
            notes="Boundary check: exactly ₹25,000 does not require Principal approval",
            created_by=users["officer"].id,
        )
        db.session.add(po_exact)
        db.session.flush()
        db.session.add(PurchaseOrderItem(
            purchase_order_id=po_exact.id, item_id=items_by_cat["SPT"][0].id,
            ordered_qty=50, received_qty=0, unit_price=Decimal("500.00"), gst_rate=Decimal("0.00"),
            line_subtotal=Decimal("25000.00"), line_gst=Decimal("0.00"), line_total=Decimal("25000.00"),
        ))

        db.session.flush()

        print("7. Generating 32 supplier quotation documents (20 PDF + 12 scanned PNG/JPG)...")
        # Create 3 Purchase Requests
        prs = []
        for idx, school in enumerate(schools):
            pr = PurchaseRequest(
                pr_number=f"PR-2026-{idx+1:03d}",
                school_id=school.id,
                requested_by=users["officer"].id,
                required_by_date=today + timedelta(days=10),
                status="quoted",
                notes=f"Term replenishment request for {school.name}",
            )
            db.session.add(pr)
            db.session.flush()
            for it in [items_by_cat["STN"][0], items_by_cat["LAB"][0], items_by_cat["CLN"][0]]:
                db.session.add(PurchaseRequestItem(purchase_request_id=pr.id, item_id=it.id, requested_qty=50))
            prs.append(pr)
        db.session.flush()

        upload_dir = Path(app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(parents=True, exist_ok=True)

        # Wording variations to test catalogue fuzzy matching!
        alt_names = {
            "A4 Paper Ream 70gsm": "A4 70gsm copier paper 500s",
            "Beaker 100ml Borosilicate": "Borosilicate 100ml glass beaker",
            "White Phenyl 5L": "Pine disinfectant phenyl 5 litre can",
            "Football Size 5 PU": "Match quality PU football No.5",
            "Blue Ball Pen": "0.7mm blue ballpoint writing pen",
            "Dustless Chalk White": "Calcium carbonate white chalk 100s",
        }

        for q_idx in range(1, 33):
            is_scanned = q_idx > 20  # 12 scanned quotations (>= 10 requirement)
            sp = suppliers[(q_idx - 1) % len(suppliers)]
            meta = sup_meta[sp.id]
            pr = prs[(q_idx - 1) % len(prs)]
            q_num = f"QT-2026-{q_idx:03d}"
            q_date = today - timedelta(days=rng.randint(2, 28))

            # Intentionally create some expired quotations (q_idx in 5, 14, 24)
            if q_idx in (5, 14, 24):
                val_date = today - timedelta(days=rng.randint(4, 15))
            else:
                val_date = today + timedelta(days=rng.randint(10, 45))

            header = {
                "supplier_name": sp.name,
                "quotation_number": q_num,
                "quotation_date": q_date,
                "validity_date": val_date,
                "delivery_terms": f"Delivery within {meta['lead']} calendar days to school gate",
            }

            cat_pick = meta["cats"][q_idx % len(meta["cats"])]
            picked = rng.sample(items_by_cat[cat_pick], k=min(3, len(items_by_cat[cat_pick])))
            if q_idx <= 6:
                picked[0] = items_by_cat["STN"][0]  # Ensure comparable A4 paper quotes

            line_specs = []
            for li_idx, it in enumerate(picked, start=1):
                raw_desc = alt_names.get(it.name, it.name)
                qty = max(it.moq, it.pack_size * rng.randint(4, 10))
                si = supplier_items_map.get((sp.id, it.id))
                uprice = float(si.base_price_excl_gst) if si else float(it.reference_unit_cost)
                # Intentionally inject >15% price anomaly on select quotations
                if q_idx in (3, 12, 22, 28) and li_idx == 1:
                    uprice = round(uprice * 1.24, 2)
                gst_r = float(it.standard_gst_rate)
                computed_total = round(qty * uprice * (1.0 + gst_r / 100.0), 2)
                # Intentionally inject arithmetic mismatch on quotes 9 and 26
                if q_idx in (9, 26) and li_idx == 1:
                    stated_total = round(computed_total + 450.0, 2)
                else:
                    stated_total = computed_total
                line_specs.append({
                    "item": it,
                    "raw_description": raw_desc,
                    "unit": it.base_unit,
                    "quantity": qty,
                    "unit_price": uprice,
                    "gst_rate": gst_r,
                    "line_total": stated_total,
                })

            if is_scanned:
                ext = "png" if q_idx % 2 == 0 else "jpg"
                fpath = upload_dir / f"seed_{q_num}.{ext}"
                _create_scanned_image(fpath, header, line_specs, rng)
                ex_status = "extracted_low_confidence"
                ex_conf = Decimal(str(round(rng.uniform(62.0, 79.5), 1)))
                ex_notes = "Scanned quotation sample (seeded). Low-confidence fields highlighted for Purchase Officer review."
                is_ver = False
            else:
                ext = "pdf"
                fpath = upload_dir / f"seed_{q_num}.pdf"
                _create_digital_pdf(fpath, header, line_specs)
                ex_status = "verified" if q_idx <= 16 else "extracted"
                ex_conf = Decimal(str(round(rng.uniform(91.0, 96.5), 1)))
                ex_notes = "Digital PDF extracted via PyMuPDF text layer."
                is_ver = (q_idx <= 16)

            qt = Quotation(
                quotation_number=q_num,
                purchase_request_id=pr.id,
                supplier_id=sp.id,
                supplier_name_extracted=sp.name,
                file_path=str(fpath),
                original_filename=fpath.name,
                file_type=ext,
                file_size_bytes=fpath.stat().st_size,
                is_scanned=is_scanned,
                quotation_date=q_date,
                validity_date=val_date,
                delivery_terms=header["delivery_terms"],
                extraction_status=ex_status,
                extraction_confidence=ex_conf,
                extraction_notes=ex_notes,
                verified_by=users["officer"].id if is_ver else None,
                verified_at=datetime.now(timezone.utc) if is_ver else None,
                uploaded_by=users["officer"].id,
            )
            db.session.add(qt)
            db.session.flush()

            for li_idx, ls in enumerate(line_specs, start=1):
                it = ls["item"]
                m_conf = 92.5 if not is_scanned else round(rng.uniform(58.0, 84.0), 1)
                eff = compute_effective_base_price(
                    Decimal(str(ls["unit_price"])), Decimal(str(ls["gst_rate"])), False, ls["unit"], it
                )
                db.session.add(QuotationItem(
                    quotation_id=qt.id,
                    line_number=li_idx,
                    raw_description=ls["raw_description"],
                    matched_item_id=it.id,
                    match_confidence=Decimal(str(m_conf)),
                    unit=ls["unit"],
                    quantity=Decimal(str(ls["quantity"])),
                    unit_price=Decimal(str(ls["unit_price"])),
                    gst_rate=Decimal(str(ls["gst_rate"])),
                    gst_inclusive=False,
                    discount_amount=Decimal("0.00"),
                    freight_charge=Decimal("0.00"),
                    line_total=Decimal(str(ls["line_total"])),
                    effective_base_unit_price_incl_gst=eff,
                    field_confidences_json=json.dumps({
                        "raw_description": float(ex_conf),
                        "unit_price": float(ex_conf) - (4 if is_scanned else 0),
                        "gst_rate": float(ex_conf) - (6 if is_scanned else 0),
                        "line_total": float(ex_conf) - (5 if is_scanned else 0),
                        "item_match": m_conf,
                    }),
                    is_verified=is_ver,
                ))
            db.session.flush()
            validate_quotation(qt)

        db.session.commit()

        print("8. Running Supplier Evaluations, ML Demand Forecasting & Reorder Advisory...")
        ev_list = evaluate_all_suppliers()
        print(f"   -> Evaluated {len(ev_list)} suppliers.")
        fc_res = run_demand_forecasting()
        print(f"   -> Generated {fc_res.get('forecasts_generated', 0)} forecasts across {fc_res.get('forecast_months')}.")
        for ev in fc_res.get("evaluations", []):
            print(f"      [{ev['category_name']}] Model MAE={ev['model_mae']:.2f} vs Baseline MAE={ev['baseline_mae']:.2f} | Winner: {ev['winner']}")
        recs = generate_reorder_recommendations()
        print(f"   -> Generated {len(recs)} shortage/reorder recommendations.")
        print("Seeding completed successfully!")


if __name__ == "__main__":
    seed_database(reset=("--reset" in sys.argv))
