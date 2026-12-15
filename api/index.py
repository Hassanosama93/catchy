import os
import enum
import traceback
from datetime import date, datetime, timedelta
from typing import Optional, List, Any
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, Boolean, ForeignKey, Date, Enum, Numeric, DateTime, func, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# ==================== 1. الاتصال بقاعدة البيانات ====================
DATABASE_URL = os.getenv("DATABASE_URL", "")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = None
SessionLocal = None

if DATABASE_URL:
    try:
        engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    except Exception as e:
        print("Engine creation error:", e)

Base = declarative_base()

# ==================== 2. القوائم الثابتة ====================
class ExpenseSource(str, enum.Enum):
    inside = "الداخل"
    cash_treasury = "عهدة Cash"
    insta_treasury = "عهدة Insta"

class PaymentMethod(str, enum.Enum):
    cash = "Cash"
    insta = "Insta"
    none = "None"

class TreasuryType(str, enum.Enum):
    inside = "الداخل"
    cash = "عهدة Cash"
    insta = "عهدة Insta"

class MovementType(str, enum.Enum):
    addition = "إضافة"
    withdrawal = "سحب"

# ==================== 3. جداول قاعدة البيانات ====================
class BusinessDay(Base):
    __tablename__ = 'business_days'
    id = Column(Integer, primary_key=True)
    business_date = Column(Date, unique=True, nullable=False)
    status = Column(String, default="OPEN")
    opening_treasury = Column(Numeric(10, 2), default=0.00)
    transfer_treasury = Column(Numeric(10, 2), default=0.00)
    is_manual_opening = Column(Boolean, default=False)
    closed_at = Column(DateTime, nullable=True)

class Employee(Base):
    __tablename__ = 'employees'
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    basic_salary = Column(Numeric(10, 2), default=0.00)
    initial_loan_debt = Column(Numeric(10, 2), default=0.00)
    shift = Column(String, default="")
    night_washes = Column(Integer, default=0)
    night_bonus = Column(Numeric(10, 2), default=0.00)
    created_month = Column(String, default="")
    is_active = Column(Boolean, default=True)

class ExpenseCategory(Base):
    __tablename__ = 'expense_categories'
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True)

class PurchaseCategory(Base):
    __tablename__ = 'purchase_categories'
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True)

class AdminExpenseCategory(Base):
    __tablename__ = 'admin_expense_categories'
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    is_active = Column(Boolean, default=True)

class Order(Base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True)
    business_day_id = Column(Integer, ForeignKey('business_days.id'), nullable=False)
    booking_date = Column(Date, nullable=False)
    branch = Column(String, default="الشروق")
    area = Column(String, nullable=True)
    customer_name = Column(String, nullable=False)
    customer_phone = Column(String, nullable=True)
    assigned_employee = Column(String, nullable=True)
    service_type = Column(String, default="غسيل خارجي فقط")
    wash_type = Column(String, default="غسلة عادية")
    appointment_time = Column(String, nullable=True)
    is_subscription = Column(Boolean, default=False)
    price = Column(Numeric(10, 2), default=0.00)
    payment_method = Column(Enum(PaymentMethod), default=PaymentMethod.none)
    status = Column(String, default="pending")
    is_collected = Column(Boolean, default=False)
    notes = Column(String, nullable=True)

class Expense(Base):
    __tablename__ = 'expenses'
    id = Column(Integer, primary_key=True)
    business_day_id = Column(Integer, ForeignKey('business_days.id'), nullable=False)
    expense_date = Column(Date, nullable=False)
    branch = Column(String, default="عام")
    person_entity = Column(String, nullable=False)
    expense_type = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    source = Column(Enum(ExpenseSource), default=ExpenseSource.inside)
    description = Column(String, nullable=True)

class AdminExpense(Base):
    __tablename__ = 'admin_expenses'
    id = Column(Integer, primary_key=True)
    expense_date = Column(Date, nullable=False)
    category = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(String, default="حساب بنكي")
    description = Column(String, nullable=True)

class CompanyRevenue(Base):
    __tablename__ = 'company_revenues'
    id = Column(Integer, primary_key=True)
    revenue_date = Column(Date, nullable=False)
    category = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(String, default="InstaPay")
    description = Column(String, nullable=True)

class Penalty(Base):
    __tablename__ = 'penalties'
    id = Column(Integer, primary_key=True)
    penalty_date = Column(Date, nullable=False)
    employee_name = Column(String, nullable=False)
    entry_type = Column(String, default="خصم")
    amount = Column(Numeric(10, 2), nullable=False)
    notes = Column(String, nullable=True)

class AppSetting(Base):
    __tablename__ = 'app_settings'
    id = Column(Integer, primary_key=True)
    key = Column(String, unique=True, nullable=False)
    value = Column(String, default="0")

class PayrollBonus(Base):
    __tablename__ = 'payroll_bonuses'
    id = Column(Integer, primary_key=True)
    month_key = Column(String, nullable=False)
    employee_name = Column(String, nullable=False)
    manual_bonus = Column(Numeric(10, 2), default=0.00)
    night_washes = Column(Integer, default=0)
    notes = Column(String, nullable=True)

class EmployeeSalaryHistory(Base):
    __tablename__ = 'employee_salary_history'
    id = Column(Integer, primary_key=True)
    month_key = Column(String, nullable=False)
    employee_name = Column(String, nullable=False)
    basic_salary = Column(Numeric(10, 2), default=0.00)
    shift = Column(String, default="")

class PayrollSnapshot(Base):
    __tablename__ = 'payroll_snapshots'
    id = Column(Integer, primary_key=True)
    month_key = Column(String, nullable=False)
    employee_name = Column(String, nullable=False)
    shift = Column(String, default="")
    basic_salary = Column(Numeric(10, 2), default=0.00)
    auto_bonus = Column(Numeric(10, 2), default=0.00)
    manual_bonus = Column(Numeric(10, 2), default=0.00)
    rewards = Column(Numeric(10, 2), default=0.00)
    draws = Column(Numeric(10, 2), default=0.00)
    loan_installment = Column(Numeric(10, 2), default=0.00)
    penalties = Column(Numeric(10, 2), default=0.00)
    unpaid_days = Column(Integer, default=0)
    unpaid_deduction = Column(Numeric(10, 2), default=0.00)
    night_washes = Column(Integer, default=0)
    total_deductions = Column(Numeric(10, 2), default=0.00)
    net_salary = Column(Numeric(10, 2), default=0.00)
    closed_at = Column(DateTime, nullable=True)

class NightShiftLog(Base):
    __tablename__ = 'night_shift_logs'
    id = Column(Integer, primary_key=True)
    log_date = Column(Date, nullable=False)
    employee_name = Column(String, nullable=False)
    washes_count = Column(Integer, default=0)
    bonus_amount = Column(Numeric(10, 2), default=0.00)
    notes = Column(String, nullable=True)

class Purchase(Base):
    __tablename__ = 'purchases'
    id = Column(Integer, primary_key=True)
    purchase_date = Column(Date, nullable=False)
    branch = Column(String, default="عام")
    category = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    source = Column(String, default="إدارة الشركة / خارج العهدة")
    description = Column(String, nullable=True)

class Leave(Base):
    __tablename__ = 'leaves'
    id = Column(Integer, primary_key=True)
    leave_date = Column(Date, nullable=False)
    employee_name = Column(String, nullable=False)
    leave_type = Column(String, default="من رصيده")
    notes = Column(String, nullable=True)

class Settlement(Base):
    __tablename__ = 'settlements'
    id = Column(Integer, primary_key=True)
    entity_type = Column(String, nullable=False)
    name = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    settlement_date = Column(Date, nullable=False)
    notes = Column(String, nullable=True)

# ==================== 4. إعداد السيرفر ====================
app = FastAPI(title="Catchy Finance API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_tables_checked = False

def ensure_tables():
    global _tables_checked
    if _tables_checked or not engine:
        return
    try:
        Base.metadata.create_all(bind=engine)
        alter_stmts = [
            "ALTER TABLE business_days ADD COLUMN IF NOT EXISTS is_manual_opening BOOLEAN DEFAULT FALSE;",
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS initial_loan_debt NUMERIC(10, 2) DEFAULT 0.00;",
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS shift VARCHAR DEFAULT '';",
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS night_washes INTEGER DEFAULT 0;",
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS night_bonus NUMERIC(10, 2) DEFAULT 0.00;",
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS created_month VARCHAR DEFAULT '';",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS area VARCHAR;",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS service_type VARCHAR DEFAULT 'غسيل خارجي فقط';",
            "ALTER TABLE orders ADD COLUMN IF NOT EXISTS appointment_time VARCHAR;",
            "ALTER TABLE penalties ADD COLUMN IF NOT EXISTS entry_type VARCHAR DEFAULT 'خصم';",
            "ALTER TABLE payroll_bonuses ADD COLUMN IF NOT EXISTS night_washes INTEGER DEFAULT 0;"
        ]
        with engine.connect() as conn:
            for stmt in alter_stmts:
                try:
                    conn.execute(text(stmt))
                    conn.commit()
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
        # Seed default category tables once if empty
        db = SessionLocal()
        try:
            seeded = db.query(AppSetting).filter(AppSetting.key == "categories_seeded").first()
            if not seeded:
                if db.query(ExpenseCategory).count() == 0:
                    for c in ["سحوبات من المرتب", "سلفة", "باقة", "بنزين", "خامات", "صيانة موتسيكلات", "صيانة معدات", "مشتريات للسكن"]:
                        db.add(ExpenseCategory(name=c))
                if db.query(PurchaseCategory).count() == 0:
                    for c in ["شامبو وفوط", "صيانة ماكينات", "قطع غيار", "مشتريات عدد"]:
                        db.add(PurchaseCategory(name=c))
                if db.query(AdminExpenseCategory).count() == 0:
                    for c in ["إيجار مقر", "محامي ومستشار قانوني", "تجديد رخص وسجلات", "شراء أصول وموتوسيكلات"]:
                        db.add(AdminExpenseCategory(name=c))
                db.add(AppSetting(key="categories_seeded", value="1"))
                db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
        _tables_checked = True
    except Exception as e:
        print("ensure_tables notice:", e)

def get_db():
    if not SessionLocal:
        raise HTTPException(status_code=500, detail="DATABASE_URL not configured")
    ensure_tables()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def round_money(val: Any) -> int:
    try:
        return int(round(float(val or 0)))
    except Exception:
        return 0

def normalize_branch(branch_name: Optional[str]) -> str:
    if not branch_name:
        return "الشروق"
    b = str(branch_name).strip()
    if "مدينت" in b:
        return "مدينتي"
    if "شروق" in b or "سراي" in b:
        return "الشروق"
    return b

def parse_pm(pm_val: Optional[str]) -> PaymentMethod:
    if not pm_val:
        return PaymentMethod.none
    val = str(pm_val).strip().lower()
    if val in ["cash", "كاش", "نقدي"]:
        return PaymentMethod.cash
    elif "insta" in val or "انستا" in val:
        return PaymentMethod.insta
    return PaymentMethod.none

def parse_booking_date(val: Any, fallback_date: date) -> date:
    if val is None or val == "":
        return fallback_date
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    # Excel serial date number
    if isinstance(val, (int, float)):
        try:
            if 20000 < float(val) < 90000:
                return date(1899, 12, 30) + timedelta(days=int(float(val)))
        except Exception:
            pass
    s = str(val).strip()
    if not s:
        return fallback_date
    # Check numeric string serial date
    if s.replace(".", "", 1).isdigit():
        try:
            num = float(s)
            if 20000 < num < 90000:
                return date(1899, 12, 30) + timedelta(days=int(num))
        except Exception:
            pass
    s_clean = s.split(" ")[0].split("T")[0].strip()
    for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y"]:
        try:
            return datetime.strptime(s_clean, fmt).date()
        except Exception:
            continue
    return fallback_date

def classify_service_type(service_type: Optional[str], wash_type: Optional[str] = None) -> str:
    txt = f"{service_type or ''} {wash_type or ''}"
    txt_norm = txt.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    if "داخلي" in txt_norm:
        return "ext_int"
    if "خارجي" in txt_norm:
        return "ext_only"
    return "other"

def get_bonus_rates(db: Session) -> dict:
    rows = db.query(AppSetting).all()
    kv = {r.key: r.value for r in rows}
    try:
        ext_only = float(kv.get("bonus_exterior_only", "0") or 0)
    except Exception:
        ext_only = 0.0
    try:
        ext_int = float(kv.get("bonus_exterior_interior", "0") or 0)
    except Exception:
        ext_int = 0.0
    return {
        "bonus_exterior_only": round_money(ext_only),
        "bonus_exterior_interior": round_money(ext_int)
    }

def get_or_create_business_day(t_d: date, db: Session) -> BusinessDay:
    day = db.query(BusinessDay).filter(BusinessDay.business_date == t_d).first()
    if not day:
        prev_day = db.query(BusinessDay).filter(BusinessDay.business_date < t_d).order_by(BusinessDay.business_date.desc()).first()
        prev_remaining = get_day_remaining(prev_day, db) if prev_day else 0.0
        day = BusinessDay(
            business_date=t_d,
            status="OPEN",
            opening_treasury=prev_remaining,
            transfer_treasury=0.0
        )
        db.add(day)
        db.commit()
        db.refresh(day)
    return day

def get_day_remaining(day_obj: BusinessDay, db: Session) -> float:
    if not day_obj:
        return 0.0
    t_d = day_obj.business_date
    orders = db.query(Order).filter(Order.booking_date == t_d).all()
    collected_orders = [o for o in orders if o.status == "done" and o.is_collected]
    cash_collected = sum([float(o.price) for o in collected_orders if o.payment_method == PaymentMethod.cash])

    expenses = db.query(Expense).filter(Expense.expense_date == t_d).all()
    total_expenses = sum([float(e.amount) for e in expenses])

    opening_tr = float(day_obj.opening_treasury or 0)
    transfer_tr = float(day_obj.transfer_treasury or 0)
    total_treasury = opening_tr + cash_collected + transfer_tr
    return total_treasury - total_expenses

# ==================== 5. Schemas ====================
class OrderIn(BaseModel):
    booking_date: str
    branch: Optional[str] = None
    area: Optional[str] = None
    customer_name: str
    customer_phone: Optional[str] = ""
    assigned_employee: Optional[str] = ""
    service_type: Optional[str] = "غسيل خارجي فقط"
    wash_type: Optional[str] = "غسلة عادية"
    appointment_time: Optional[str] = ""
    is_subscription: Optional[bool] = False
    price: Optional[float] = 0.0
    payment_method: Optional[str] = "None"
    status: Optional[str] = "pending"
    is_collected: Optional[bool] = False
    notes: Optional[str] = ""

class OrderUpdateIn(BaseModel):
    booking_date: Optional[str] = None
    branch: Optional[str] = None
    area: Optional[str] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    assigned_employee: Optional[str] = None
    service_type: Optional[str] = None
    wash_type: Optional[str] = None
    appointment_time: Optional[str] = None
    is_subscription: Optional[bool] = None
    price: Optional[float] = None
    payment_method: Optional[str] = None
    status: Optional[str] = None
    is_collected: Optional[bool] = None
    notes: Optional[str] = None

class BulkOrdersIn(BaseModel):
    booking_date: str
    branch: Optional[str] = None
    orders: List[dict]

class ExpenseIn(BaseModel):
    expense_date: str
    branch: Optional[str] = "عام"
    person_entity: str
    expense_type: str
    amount: float
    description: Optional[str] = ""

class AdminExpenseIn(BaseModel):
    expense_date: str
    category: str
    amount: float
    payment_method: Optional[str] = "حساب بنكي"
    description: Optional[str] = ""

class CompanyRevenueIn(BaseModel):
    revenue_date: str
    category: str
    amount: float
    payment_method: Optional[str] = "InstaPay"
    description: Optional[str] = ""

class PenaltyIn(BaseModel):
    penalty_date: str
    employee_name: str
    entry_type: Optional[str] = "خصم"
    amount: float
    notes: Optional[str] = ""

class PurchaseIn(BaseModel):
    purchase_date: str
    branch: Optional[str] = "عام"
    category: str
    amount: float
    source: Optional[str] = "العهدة المجمعة"
    description: Optional[str] = ""

class LeaveIn(BaseModel):
    leave_date: str
    employee_name: str
    leave_type: Optional[str] = "من رصيده"
    notes: Optional[str] = ""

class SettlementIn(BaseModel):
    entity_type: str
    name: str
    amount: float
    settlement_date: str
    notes: Optional[str] = ""

class UpdateTreasuryIn(BaseModel):
    shift_date: str
    opening_treasury: float
    transfer_treasury: float

class InitialLoanIn(BaseModel):
    employee_name: str
    amount: float

class SetInstallmentIn(BaseModel):
    employee_name: str
    amount: float
    shift_date: str

class BonusSettingsIn(BaseModel):
    bonus_exterior_only: float = 0.0
    bonus_exterior_interior: float = 0.0

class ManualBonusIn(BaseModel):
    month_key: str
    employee_name: str
    manual_bonus: float = 0.0
    night_washes: Optional[int] = None
    notes: Optional[str] = ""

class NightShiftLogIn(BaseModel):
    log_date: str
    employee_name: str
    washes_count: int = 0
    bonus_amount: float = 0.0
    notes: Optional[str] = ""

# ==================== 6. ENDPOINTS ====================

@app.get("/api/meta")
def get_meta(db: Session = Depends(get_db)):
    try:
        raw_emps = db.query(Employee).filter(Employee.is_active == True).order_by(Employee.id.asc()).all()
        emps = []
        for e in raw_emps:
            emps.append({
                "id": e.id, 
                "name": e.name, 
                "salary": round_money(e.basic_salary),
                "initial_loan_debt": round_money(getattr(e, 'initial_loan_debt', 0)),
                "shift": getattr(e, 'shift', "") or "",
                "night_washes": int(getattr(e, 'night_washes', 0) or 0),
                "night_bonus": round_money(getattr(e, 'night_bonus', 0))
            })
        
        cats = [c.name for c in db.query(ExpenseCategory).filter(ExpenseCategory.is_active == True).all()]
        p_cats = [c.name for c in db.query(PurchaseCategory).filter(PurchaseCategory.is_active == True).all()]
        a_cats = [c.name for c in db.query(AdminExpenseCategory).filter(AdminExpenseCategory.is_active == True).all()]

        settings = get_bonus_rates(db)

        return {
            "employees": emps,
            "categories": sorted(list(set(cats))),
            "purchase_categories": sorted(list(set(p_cats))),
            "admin_categories": sorted(list(set(a_cats))),
            "settings": settings
        }
    except Exception as e:
        return {"employees": [], "categories": [], "purchase_categories": [], "admin_categories": [], "settings": {"bonus_exterior_only": 0, "bonus_exterior_interior": 0}}

@app.post("/api/settings")
def save_bonus_settings(payload: BonusSettingsIn, db: Session = Depends(get_db)):
    for k, v in [
        ("bonus_exterior_only", str(round_money(payload.bonus_exterior_only))),
        ("bonus_exterior_interior", str(round_money(payload.bonus_exterior_interior)))
    ]:
        row = db.query(AppSetting).filter(AppSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(AppSetting(key=k, value=v))
    db.commit()
    return {"status": "ok", "settings": get_bonus_rates(db)}

@app.get("/api/day-summary")
def get_day_summary(date_str: str, db: Session = Depends(get_db)):
    try:
        t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
        day = db.query(BusinessDay).filter(BusinessDay.business_date == t_d).first()
        
        prev_day = db.query(BusinessDay).filter(BusinessDay.business_date < t_d).order_by(BusinessDay.business_date.desc()).first()
        prev_remaining = get_day_remaining(prev_day, db) if prev_day else 0.0

        if not day:
            day = BusinessDay(
                business_date=t_d, 
                status="OPEN", 
                opening_treasury=prev_remaining, 
                transfer_treasury=0.0
            )
            db.add(day)
            db.commit()
            db.refresh(day)
        else:
            is_manual = getattr(day, 'is_manual_opening', False)
            if not is_manual and prev_day:
                day.opening_treasury = prev_remaining
                db.commit()
                db.refresh(day)

        orders = db.query(Order).filter(Order.booking_date == t_d).all()
        collected_orders = [o for o in orders if o.status == "done" and o.is_collected]
        pending_collect_orders = [o for o in orders if o.status == "done" and not o.is_collected]
        cash_collected = sum([float(o.price) for o in collected_orders if o.payment_method == PaymentMethod.cash])
        insta_collected = sum([float(o.price) for o in collected_orders if o.payment_method == PaymentMethod.insta])
        total_revenue = cash_collected + insta_collected
        pending_collect_amount = sum([float(o.price) for o in pending_collect_orders])

        expenses = db.query(Expense).filter(Expense.expense_date == t_d).all()
        total_expenses = sum([float(e.amount) for e in expenses])

        opening_tr = float(day.opening_treasury or 0)
        transfer_tr = float(day.transfer_treasury or 0)
        total_treasury = opening_tr + cash_collected + transfer_tr
        remaining_treasury = total_treasury - total_expenses

        return {
            "day": {
                "id": day.id,
                "date": day.business_date.strftime("%Y-%m-%d"),
                "status": day.status,
                "opening_treasury": round_money(opening_tr),
                "transfer_treasury": round_money(transfer_tr),
                "cash_collected": round_money(cash_collected),
                "total_treasury": round_money(total_treasury),
                "total_expenses": round_money(total_expenses),
                "remaining_treasury": round_money(remaining_treasury),
                "is_manual_opening": getattr(day, 'is_manual_opening', False)
            },
            "revenue": {
                "cash": round_money(cash_collected),
                "insta": round_money(insta_collected),
                "total": round_money(total_revenue),
                "pending_collection_count": len(pending_collect_orders),
                "pending_collection_amount": round_money(pending_collect_amount)
            }
        }
    except Exception as e:
        return {
            "day": {"opening_treasury": 0, "transfer_treasury": 0, "cash_collected": 0, "total_treasury": 0, "total_expenses": 0, "remaining_treasury": 0, "is_manual_opening": False},
            "revenue": {"cash": 0, "insta": 0, "total": 0, "pending_collection_count": 0, "pending_collection_amount": 0}
        }

@app.post("/api/update-treasury")
def update_treasury(payload: UpdateTreasuryIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.shift_date, "%Y-%m-%d").date()
    day = db.query(BusinessDay).filter(BusinessDay.business_date == t_d).first()
    if not day:
        day = BusinessDay(business_date=t_d, status="OPEN")
        db.add(day)
    day.opening_treasury = payload.opening_treasury
    day.transfer_treasury = payload.transfer_treasury
    try:
        day.is_manual_opening = True
    except Exception:
        pass
    db.commit()
    return {"status": "ok"}

@app.post("/api/reset-opening-treasury")
def reset_opening_treasury(shift_date: str, db: Session = Depends(get_db)):
    t_d = datetime.strptime(shift_date, "%Y-%m-%d").date()
    day = db.query(BusinessDay).filter(BusinessDay.business_date == t_d).first()
    if day:
        try:
            day.is_manual_opening = False
        except Exception:
            pass
        prev_day = db.query(BusinessDay).filter(BusinessDay.business_date < t_d).order_by(BusinessDay.business_date.desc()).first()
        day.opening_treasury = get_day_remaining(prev_day, db) if prev_day else 0.0
        db.commit()
    return {"status": "ok"}

@app.get("/api/bookings")
def get_bookings(date_str: str, branch: Optional[str] = None, db: Session = Depends(get_db)):
    t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
    q = db.query(Order).filter(Order.booking_date == t_d)
    if branch and branch not in ["الكل", "all", "ALL", ""]:
        clean_branch = normalize_branch(branch)
        q = q.filter(Order.branch == clean_branch)
    orders = q.order_by(Order.id.asc()).all()
    return [{
        "id": o.id,
        "date": o.booking_date.strftime("%Y-%m-%d"),
        "booking_date": o.booking_date.strftime("%Y-%m-%d"),
        "branch": o.branch,
        "area": getattr(o, 'area', None) or o.branch,
        "customer_name": o.customer_name,
        "customer_phone": o.customer_phone or "",
        "assigned_employee": o.assigned_employee or "",
        "service_type": getattr(o, 'service_type', None) or "غسيل خارجي فقط",
        "wash_type": o.wash_type or "غسلة عادية",
        "appointment_time": getattr(o, 'appointment_time', None) or "",
        "is_subscription": o.is_subscription,
        "price": round_money(o.price),
        "payment_method": o.payment_method.value if o.payment_method else "None",
        "status": o.status,
        "is_collected": o.is_collected,
        "notes": o.notes or ""
    } for o in orders]

@app.post("/api/bookings")
def add_booking(payload: OrderIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.booking_date, "%Y-%m-%d").date()
    day = get_or_create_business_day(t_d, db)

    pm = parse_pm(payload.payment_method)
    raw_area = (payload.area or payload.branch or "الشروق").strip()
    final_branch = normalize_branch(payload.branch or raw_area)

    emp_name = (payload.assigned_employee or "").strip()
    if emp_name:
        existing_emp = db.query(Employee).filter(Employee.name == emp_name).first()
        if not existing_emp:
            db.add(Employee(name=emp_name, basic_salary=0.0, is_active=True))
            db.commit()

    w_type = (payload.wash_type or "غسلة عادية").strip()
    s_type = (payload.service_type or "غسيل خارجي فقط").strip()
    is_sub = ("شتراك" in w_type) or bool(payload.is_subscription)
    final_status = payload.status or ("done" if pm in [PaymentMethod.cash, PaymentMethod.insta] else "pending")

    o = Order(
        business_day_id=day.id,
        booking_date=t_d,
        branch=final_branch,
        area=raw_area,
        customer_name=payload.customer_name.strip(),
        customer_phone=(payload.customer_phone or "").strip(),
        assigned_employee=emp_name,
        service_type=s_type,
        wash_type=w_type,
        appointment_time=(payload.appointment_time or "").strip(),
        is_subscription=is_sub,
        price=round_money(payload.price),
        payment_method=pm,
        status=final_status,
        is_collected=bool(payload.is_collected),
        notes=payload.notes or ""
    )
    db.add(o)
    db.commit()
    return {"status": "ok", "id": o.id}

@app.post("/api/bookings/bulk")
def add_bulk_bookings(payload: BulkOrdersIn, db: Session = Depends(get_db)):
    fallback_date = datetime.strptime(payload.booking_date, "%Y-%m-%d").date()
    existing_emps = {e.name: e for e in db.query(Employee).all()}
    day_cache = {}
    new_orders = []
    imported_dates = set()

    for item in payload.orders:
        clean_item = {str(k).strip(): v for k, v in item.items() if v is not None and str(v).strip() != ""}
        c_name = str(
            clean_item.get("customer_name")
            or clean_item.get("اسم العميل")
            or clean_item.get("العميل")
            or ""
        ).strip()
        if not c_name:
            continue

        raw_date = (
            clean_item.get("booking_date")
            or clean_item.get("اليوم")
            or clean_item.get("التاريخ")
            or clean_item.get("date")
        )
        row_date = parse_booking_date(raw_date, fallback_date)

        if row_date not in day_cache:
            day_cache[row_date] = get_or_create_business_day(row_date, db)

        c_phone = str(
            clean_item.get("customer_phone")
            or clean_item.get("الموبيل")
            or clean_item.get("الموبايل")
            or clean_item.get("الهاتف")
            or clean_item.get("تليفون")
            or clean_item.get("رقم التليفون")
            or ""
        ).strip()
        if c_phone.isdigit() and len(c_phone) == 10 and c_phone.startswith("1"):
            c_phone = "0" + c_phone

        raw_area = str(
            clean_item.get("area")
            or clean_item.get("المنطقة")
            or clean_item.get("المنطقه")
            or clean_item.get("branch")
            or clean_item.get("الفرع")
            or payload.branch
            or "الشروق"
        ).strip()
        row_branch = normalize_branch(raw_area)

        s_type = str(
            clean_item.get("service_type")
            or clean_item.get("نوع الخدمة")
            or clean_item.get("نوع الخدمه")
            or clean_item.get("الخدمة")
            or "غسيل خارجي فقط"
        ).strip()

        w_type = str(
            clean_item.get("wash_type")
            or clean_item.get("نوع الغسلة")
            or clean_item.get("نوع الغسله")
            or "غسلة عادية"
        ).strip()
        is_sub = ("شتراك" in w_type) or bool(clean_item.get("is_subscription"))

        appt_time = str(
            clean_item.get("appointment_time")
            or clean_item.get("المعاد")
            or clean_item.get("الموعد")
            or clean_item.get("الوقت")
            or ""
        ).strip()

        emp_name = str(
            clean_item.get("assigned_employee")
            or clean_item.get("اسم العامل")
            or clean_item.get("اسم الموظف")
            or clean_item.get("الموظف")
            or clean_item.get("الكابتن")
            or clean_item.get("العامل")
            or clean_item.get("الفني")
            or clean_item.get("القائم بالغسيل")
            or clean_item.get("مسؤول الغسيل")
            or clean_item.get("مسئول الغسيل")
            or clean_item.get("employee")
            or ""
        ).strip()

        if emp_name and emp_name not in existing_emps:
            new_emp = Employee(name=emp_name, basic_salary=0.0, is_active=True)
            db.add(new_emp)
            db.commit()
            existing_emps[emp_name] = new_emp

        pm = parse_pm(clean_item.get("payment_method") or clean_item.get("طريقة الدفع") or clean_item.get("الدفع"))
        auto_status = "done" if pm in [PaymentMethod.cash, PaymentMethod.insta] else "pending"

        try:
            raw_price = clean_item.get("price") or clean_item.get("السعر") or clean_item.get("المبلغ") or clean_item.get("القيمة") or 0
            price_val = round_money(str(raw_price).replace(",", "").strip())
        except Exception:
            price_val = 0.0

        day_obj = day_cache[row_date]
        o = Order(
            business_day_id=day_obj.id,
            booking_date=row_date,
            branch=row_branch,
            area=raw_area,
            customer_name=c_name,
            customer_phone=c_phone,
            assigned_employee=emp_name,
            service_type=s_type,
            wash_type=w_type,
            appointment_time=appt_time,
            is_subscription=is_sub,
            price=price_val,
            payment_method=pm,
            status=auto_status,
            is_collected=False,
            notes=str(clean_item.get("notes") or clean_item.get("ملاحظات") or "")
        )
        new_orders.append(o)
        imported_dates.add(row_date.strftime("%Y-%m-%d"))

    if new_orders:
        db.add_all(new_orders)
        db.commit()
    return {
        "status": "ok",
        "count": len(new_orders),
        "skipped": 0,
        "dates": sorted(list(imported_dates))
    }

@app.put("/api/bookings/{order_id}")
def update_booking(order_id: int, payload: OrderUpdateIn, db: Session = Depends(get_db)):
    o = db.query(Order).get(order_id)
    if not o: 
        raise HTTPException(status_code=404, detail="Order not found")
        
    if payload.booking_date is not None and payload.booking_date.strip():
        new_d = datetime.strptime(payload.booking_date.strip(), "%Y-%m-%d").date()
        day = get_or_create_business_day(new_d, db)
        o.booking_date = new_d
        o.business_day_id = day.id
    if payload.area is not None:
        raw_area = payload.area.strip()
        o.area = raw_area
        o.branch = normalize_branch(payload.branch or raw_area)
    elif payload.branch is not None:
        o.branch = normalize_branch(payload.branch)
        if not getattr(o, 'area', None):
            o.area = o.branch
    if payload.customer_name is not None:
        o.customer_name = payload.customer_name.strip()
    if payload.customer_phone is not None:
        o.customer_phone = payload.customer_phone.strip()
    if payload.assigned_employee is not None:
        emp_clean = payload.assigned_employee.strip()
        o.assigned_employee = emp_clean
        if emp_clean:
            exist = db.query(Employee).filter(Employee.name == emp_clean).first()
            if not exist:
                db.add(Employee(name=emp_clean, basic_salary=0.0, is_active=True))
                db.commit()
    if payload.service_type is not None:
        o.service_type = payload.service_type.strip()
    if payload.wash_type is not None:
        o.wash_type = payload.wash_type.strip()
        o.is_subscription = ("شتراك" in o.wash_type)
    if payload.appointment_time is not None:
        o.appointment_time = payload.appointment_time.strip()
    if payload.is_subscription is not None:
        o.is_subscription = payload.is_subscription
    if payload.price is not None:
        o.price = round_money(payload.price)
    if payload.payment_method is not None:
        o.payment_method = parse_pm(payload.payment_method)
    if payload.status is not None:
        o.status = payload.status
    if payload.is_collected is not None:
        o.is_collected = payload.is_collected
    if payload.notes is not None:
        o.notes = payload.notes

    db.commit()
    db.refresh(o)
    return {"status": "ok", "order_id": o.id}

@app.delete("/api/bookings/{order_id}")
def delete_booking(order_id: int, db: Session = Depends(get_db)):
    db.query(Order).filter(Order.id == order_id).delete()
    db.commit()
    return {"status": "ok"}

@app.get("/api/expenses")
def get_expenses(date_str: str, db: Session = Depends(get_db)):
    t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
    exps = db.query(Expense).filter(Expense.expense_date == t_d).all()
    return [{"id": e.id, "date": e.expense_date.strftime("%Y-%m-%d"), "branch": e.branch, "person": e.person_entity, "type": e.expense_type, "amount": round_money(e.amount), "notes": e.description or ""} for e in exps]

@app.post("/api/expenses")
def add_expense(payload: ExpenseIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.expense_date, "%Y-%m-%d").date()
    day = get_or_create_business_day(t_d, db)
        
    db.add(Expense(
        business_day_id=day.id, 
        expense_date=t_d, 
        branch=payload.branch or "عام", 
        person_entity=payload.person_entity, 
        expense_type=payload.expense_type, 
        amount=payload.amount, 
        description=payload.description
    ))
    db.commit()
    return {"status": "ok"}

@app.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int, db: Session = Depends(get_db)):
    db.query(Expense).filter(Expense.id == expense_id).delete()
    db.commit()
    return {"status": "ok"}

@app.get("/api/penalties")
def get_penalties(date_str: Optional[str] = None, start_date: Optional[str] = None, end_date: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Penalty).order_by(Penalty.penalty_date.desc(), Penalty.id.desc())
    if date_str:
        t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
        q = q.filter(Penalty.penalty_date == t_d)
    elif start_date and end_date:
        s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
        e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
        q = q.filter(Penalty.penalty_date >= s_d, Penalty.penalty_date <= e_d)
    return [{
        "id": p.id,
        "date": p.penalty_date.strftime("%Y-%m-%d"),
        "employee": p.employee_name,
        "entry_type": getattr(p, 'entry_type', None) or "خصم",
        "amount": round_money(p.amount),
        "notes": p.notes or ""
    } for p in q.all()]

@app.post("/api/penalties")
def add_penalty(payload: PenaltyIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.penalty_date, "%Y-%m-%d").date()
    e_type = (payload.entry_type or "خصم").strip()
    db.add(Penalty(penalty_date=t_d, employee_name=payload.employee_name, entry_type=e_type, amount=payload.amount, notes=payload.notes))
    db.commit()
    return {"status": "ok"}

@app.put("/api/penalties/{penalty_id}")
def update_penalty(penalty_id: int, payload: PenaltyIn, db: Session = Depends(get_db)):
    p = db.query(Penalty).get(penalty_id)
    if not p:
        raise HTTPException(status_code=404, detail="السجل غير موجود")
    p.employee_name = payload.employee_name.strip()
    p.entry_type = (payload.entry_type or "خصم").strip()
    p.amount = payload.amount
    p.penalty_date = datetime.strptime(payload.penalty_date, "%Y-%m-%d").date()
    p.notes = payload.notes
    db.commit()
    return {"status": "ok"}

@app.delete("/api/penalties/{penalty_id}")
def delete_penalty(penalty_id: int, db: Session = Depends(get_db)):
    db.query(Penalty).filter(Penalty.id == penalty_id).delete()
    db.commit()
    return {"status": "ok"}

@app.get("/api/purchases")
def get_purchases(date_str: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Purchase).order_by(Purchase.purchase_date.desc())
    if date_str:
        t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
        q = q.filter(Purchase.purchase_date == t_d)
    return [{"id": p.id, "date": p.purchase_date.strftime("%Y-%m-%d"), "branch": p.branch, "category": p.category, "amount": round_money(p.amount), "source": p.source, "description": p.description or ""} for p in q.all()]

@app.post("/api/purchases")
def add_purchase(payload: PurchaseIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.purchase_date, "%Y-%m-%d").date()
    db.add(Purchase(
        purchase_date=t_d, 
        branch=payload.branch or "عام", 
        category=payload.category, 
        amount=payload.amount, 
        source=payload.source or "إدارة الشركة / خارج العهدة", 
        description=payload.description
    ))
    db.commit()
    return {"status": "ok"}

@app.delete("/api/purchases/{purchase_id}")
def delete_purchase(purchase_id: int, db: Session = Depends(get_db)):
    db.query(Purchase).filter(Purchase.id == purchase_id).delete()
    db.commit()
    return {"status": "ok"}

@app.get("/api/admin-expenses")
def get_admin_expenses(db: Session = Depends(get_db)):
    items = db.query(AdminExpense).order_by(AdminExpense.expense_date.desc()).all()
    return [{"id": a.id, "date": a.expense_date.strftime("%Y-%m-%d"), "category": a.category, "amount": int(a.amount), "payment_method": a.payment_method, "description": a.description or ""} for a in items]

@app.post("/api/admin-expenses")
def add_admin_expense(payload: AdminExpenseIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.expense_date, "%Y-%m-%d").date()
    db.add(AdminExpense(
        expense_date=t_d, 
        category=payload.category, 
        amount=payload.amount, 
        payment_method=payload.payment_method, 
        description=payload.description
    ))
    db.commit()
    return {"status": "ok"}

@app.delete("/api/admin-expenses/{item_id}")
def delete_admin_expense(item_id: int, db: Session = Depends(get_db)):
    db.query(AdminExpense).filter(AdminExpense.id == item_id).delete()
    db.commit()
    return {"status": "ok"}

# ==================== قسم الإيرادات الإضافية للشركة ====================

@app.get("/api/revenues")
def get_revenues(start_date: Optional[str] = None, end_date: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(CompanyRevenue).order_by(CompanyRevenue.revenue_date.desc(), CompanyRevenue.id.desc())
    if start_date and end_date:
        s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
        e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
        q = q.filter(CompanyRevenue.revenue_date >= s_d, CompanyRevenue.revenue_date <= e_d)
    items = q.all()
    return [{
        "id": r.id,
        "date": r.revenue_date.strftime("%Y-%m-%d"),
        "category": r.category,
        "amount": round_money(r.amount),
        "payment_method": r.payment_method or "InstaPay",
        "description": r.description or ""
    } for r in items]

@app.post("/api/revenues")
def add_revenue(payload: CompanyRevenueIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.revenue_date, "%Y-%m-%d").date()
    db.add(CompanyRevenue(
        revenue_date=t_d,
        category=payload.category.strip(),
        amount=round_money(payload.amount),
        payment_method=(payload.payment_method or "InstaPay").strip(),
        description=payload.description or ""
    ))
    db.commit()
    return {"status": "ok"}

@app.put("/api/revenues/{item_id}")
def update_revenue(item_id: int, payload: CompanyRevenueIn, db: Session = Depends(get_db)):
    r = db.query(CompanyRevenue).get(item_id)
    if not r:
        raise HTTPException(status_code=404, detail="السجل غير موجود")
    r.revenue_date = datetime.strptime(payload.revenue_date, "%Y-%m-%d").date()
    r.category = payload.category.strip()
    r.amount = round_money(payload.amount)
    r.payment_method = (payload.payment_method or "InstaPay").strip()
    r.description = payload.description or ""
    db.commit()
    return {"status": "ok"}

@app.delete("/api/revenues/{item_id}")
def delete_revenue(item_id: int, db: Session = Depends(get_db)):
    db.query(CompanyRevenue).filter(CompanyRevenue.id == item_id).delete()
    db.commit()
    return {"status": "ok"}

@app.get("/api/leaves")
def get_leaves(start_date: Optional[str] = None, end_date: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Leave).order_by(Leave.leave_date.desc(), Leave.id.desc())
    if start_date and end_date:
        s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
        e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
        q = q.filter(Leave.leave_date >= s_d, Leave.leave_date <= e_d)
    return [{"id": l.id, "date": l.leave_date.strftime("%Y-%m-%d"), "employee": l.employee_name, "leave_type": l.leave_type, "notes": l.notes or ""} for l in q.all()]

@app.delete("/api/archive/cleanup")
def cleanup_old_archive(target: str, before_date: str, db: Session = Depends(get_db)):
    b_d = datetime.strptime(before_date, "%Y-%m-%d").date()
    deleted_penalties = 0
    deleted_leaves = 0
    if target in ["penalties", "all"]:
        deleted_penalties = db.query(Penalty).filter(Penalty.penalty_date < b_d).delete()
    if target in ["leaves", "all"]:
        deleted_leaves = db.query(Leave).filter(Leave.leave_date < b_d).delete()
    db.commit()
    return {"status": "ok", "deleted_penalties": deleted_penalties, "deleted_leaves": deleted_leaves}

@app.post("/api/leaves")
def add_leave(payload: LeaveIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.leave_date, "%Y-%m-%d").date()
    db.add(Leave(leave_date=t_d, employee_name=payload.employee_name, leave_type=payload.leave_type, notes=payload.notes))
    db.commit()
    return {"status": "ok"}

@app.put("/api/leaves/{leave_id}")
def update_leave(leave_id: int, payload: LeaveIn, db: Session = Depends(get_db)):
    l = db.query(Leave).get(leave_id)
    if not l:
        raise HTTPException(status_code=404, detail="الإجازة غير موجودة")
    l.employee_name = payload.employee_name.strip()
    l.leave_type = payload.leave_type
    l.leave_date = datetime.strptime(payload.leave_date, "%Y-%m-%d").date()
    l.notes = payload.notes
    db.commit()
    return {"status": "ok"}

@app.delete("/api/leaves/{leave_id}")
def delete_leave(leave_id: int, db: Session = Depends(get_db)):
    db.query(Leave).filter(Leave.id == leave_id).delete()
    db.commit()
    return {"status": "ok"}

# ==================== إدارة السلف والأقساط والتعديل ====================

@app.post("/api/set-initial-loan")
def set_initial_loan(payload: InitialLoanIn, db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.name == payload.employee_name.strip()).first()
    if not emp:
        emp = Employee(name=payload.employee_name.strip(), basic_salary=0.0, is_active=True)
        db.add(emp)
    emp.initial_loan_debt = payload.amount
    db.commit()
    return {"status": "ok"}

@app.post("/api/set-loan-installment")
def set_loan_installment(payload: SetInstallmentIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.shift_date, "%Y-%m-%d").date()
    s_month = t_d.replace(day=1)
    if s_month.month == 12:
        e_month = date(s_month.year + 1, 1, 1) - timedelta(days=1)
    else:
        e_month = date(s_month.year, s_month.month + 1, 1) - timedelta(days=1)

    existing = db.query(Settlement).filter(
        Settlement.name == payload.employee_name.strip(),
        Settlement.entity_type == "employee",
        Settlement.settlement_date >= s_month,
        Settlement.settlement_date <= e_month
    ).first()

    if payload.amount <= 0:
        if existing:
            db.delete(existing)
            db.commit()
        return {"status": "ok", "message": "تم إلغاء القسط"}

    if existing:
        existing.amount = payload.amount
        existing.settlement_date = t_d
    else:
        db.add(Settlement(
            entity_type="employee",
            name=payload.employee_name.strip(),
            amount=payload.amount,
            settlement_date=t_d,
            notes="قسط سداد سلفة"
        ))
    db.commit()
    return {"status": "ok", "amount": payload.amount}

@app.post("/api/set-manual-bonus")
def set_manual_bonus(payload: ManualBonusIn, db: Session = Depends(get_db)):
    mk = payload.month_key.strip()[:7]
    emp_name = payload.employee_name.strip()
    existing = db.query(PayrollBonus).filter(
        PayrollBonus.month_key == mk,
        PayrollBonus.employee_name == emp_name
    ).first()
    if existing:
        existing.manual_bonus = round_money(payload.manual_bonus)
        if payload.night_washes is not None:
            existing.night_washes = int(payload.night_washes)
        existing.notes = payload.notes or ""
    else:
        db.add(PayrollBonus(
            month_key=mk,
            employee_name=emp_name,
            manual_bonus=round_money(payload.manual_bonus),
            night_washes=int(payload.night_washes or 0),
            notes=payload.notes or ""
        ))
    emp = db.query(Employee).filter(Employee.name == emp_name).first()
    if emp and (getattr(emp, 'shift', "") or "") == "مسائي":
        emp.night_bonus = round_money(payload.manual_bonus)
        if payload.night_washes is not None:
            emp.night_washes = int(payload.night_washes)
    db.commit()
    return {"status": "ok", "manual_bonus": round_money(payload.manual_bonus)}

def resolve_emp_for_month(emp: Employee, month_key: str, hist_by_emp: dict):
    c_m = (getattr(emp, 'created_month', "") or "").strip()
    if c_m and c_m > month_key:
        return None
    rows = hist_by_emp.get(emp.name, [])
    if rows:
        exact = [r for r in rows if r.month_key == month_key]
        if exact:
            return float(exact[-1].basic_salary or 0), (exact[-1].shift or "")
        prior = [r for r in rows if r.month_key < month_key]
        if prior:
            return float(prior[-1].basic_salary or 0), (prior[-1].shift or "")
        return float(rows[0].basic_salary or 0), (rows[0].shift or "")
    return float(emp.basic_salary or 0), (getattr(emp, 'shift', "") or "")

@app.get("/api/night-shift")
def get_night_shift_logs(date_str: str, db: Session = Depends(get_db)):
    t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
    night_emps = db.query(Employee).filter(Employee.is_active == True, Employee.shift == "مسائي").order_by(Employee.id.asc()).all()
    logs = db.query(NightShiftLog).filter(NightShiftLog.log_date == t_d).all()
    log_map = {l.employee_name: l for l in logs}
    res = []
    for emp in night_emps:
        l = log_map.get(emp.name)
        res.append({
            "employee_name": emp.name,
            "log_date": date_str,
            "washes_count": int(l.washes_count) if l else 0,
            "bonus_amount": round_money(l.bonus_amount) if l else 0,
            "notes": (l.notes or "") if l else ""
        })
    return res

@app.post("/api/night-shift")
def save_night_shift_logs(payload: dict, db: Session = Depends(get_db)):
    date_str = payload.get("log_date")
    if not date_str:
        raise HTTPException(status_code=400, detail="log_date required")
    t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
    items = payload.get("logs")
    if items is None:
        items = [payload]
    for item in items:
        emp_name = str(item.get("employee_name") or "").strip()
        if not emp_name:
            continue
        washes = int(item.get("washes_count") or 0)
        bonus = round_money(item.get("bonus_amount") or 0)
        notes = str(item.get("notes") or "")
        existing = db.query(NightShiftLog).filter(NightShiftLog.log_date == t_d, NightShiftLog.employee_name == emp_name).first()
        if existing:
            existing.washes_count = washes
            existing.bonus_amount = bonus
            existing.notes = notes
        else:
            db.add(NightShiftLog(log_date=t_d, employee_name=emp_name, washes_count=washes, bonus_amount=bonus, notes=notes))
    db.commit()
    return {"status": "ok"}

def build_live_payroll_table(s_d: date, e_d: date, db: Session):
    month_key = e_d.strftime("%Y-%m")
    employees = db.query(Employee).filter(Employee.is_active == True).order_by(Employee.id.asc()).all()
    expenses = db.query(Expense).filter(Expense.expense_date >= s_d, Expense.expense_date <= e_d).all()
    penalties = db.query(Penalty).filter(Penalty.penalty_date >= s_d, Penalty.penalty_date <= e_d).all()
    leaves = db.query(Leave).filter(Leave.leave_date >= s_d, Leave.leave_date <= e_d).all()
    settlements = db.query(Settlement).filter(Settlement.settlement_date >= s_d, Settlement.settlement_date <= e_d, Settlement.entity_type == "employee").all()
    done_orders = db.query(Order).filter(Order.booking_date >= s_d, Order.booking_date <= e_d, Order.status == "done").all()
    night_logs = db.query(NightShiftLog).filter(NightShiftLog.log_date >= s_d, NightShiftLog.log_date <= e_d).all()

    bonus_rates = get_bonus_rates(db)
    manual_bonuses = db.query(PayrollBonus).filter(PayrollBonus.month_key == month_key).all()
    manual_bonus_map = {mb.employee_name: mb for mb in manual_bonuses}

    hist_rows = db.query(EmployeeSalaryHistory).order_by(EmployeeSalaryHistory.month_key.asc(), EmployeeSalaryHistory.id.asc()).all()
    hist_by_emp = {}
    for hr in hist_rows:
        hist_by_emp.setdefault(hr.employee_name, []).append(hr)

    rows = []
    for emp in employees:
        resolved = resolve_emp_for_month(emp, month_key, hist_by_emp)
        if resolved is None:
            continue
        b_salary, emp_shift = resolved
        daily_rate = b_salary / 30.0 if b_salary > 0 else 0

        emp_draws = sum([float(e.amount) for e in expenses if e.person_entity == emp.name and e.expense_type == "سحوبات من المرتب"])
        emp_penalties = sum([float(p.amount) for p in penalties if p.employee_name == emp.name and (getattr(p, 'entry_type', None) or 'خصم') == 'خصم'])
        emp_rewards = sum([float(p.amount) for p in penalties if p.employee_name == emp.name and (getattr(p, 'entry_type', None) or 'خصم') != 'خصم'])
        unpaid_days = len([l for l in leaves if l.employee_name == emp.name and l.leave_type == "على حسابه"])
        unpaid_deduction = round_money(unpaid_days * daily_rate)

        emp_orders = [o for o in done_orders if (o.assigned_employee or "").strip() == emp.name]
        ext_only_washes = 0
        ext_int_washes = 0
        for o in emp_orders:
            cat = classify_service_type(getattr(o, 'service_type', None), o.wash_type)
            if cat == "ext_int":
                ext_int_washes += 1
            elif cat == "ext_only":
                ext_only_washes += 1

        mb_row = manual_bonus_map.get(emp.name)
        emp_night_logs = [nl for nl in night_logs if nl.employee_name == emp.name]
        daily_night_washes = sum([int(nl.washes_count or 0) for nl in emp_night_logs])
        daily_night_bonus = sum([float(nl.bonus_amount or 0) for nl in emp_night_logs])

        if emp_shift == "صباحي":
            auto_bonus = round_money(
                ext_only_washes * bonus_rates["bonus_exterior_only"]
                + ext_int_washes * bonus_rates["bonus_exterior_interior"]
            )
            manual_bonus = round_money(mb_row.manual_bonus) if mb_row else 0
            night_washes = 0
        elif emp_shift == "مسائي":
            auto_bonus = round_money(daily_night_bonus)
            night_washes = daily_night_washes
            manual_bonus = round_money(mb_row.manual_bonus) if mb_row else 0
        else:
            auto_bonus = 0
            night_washes = 0
            manual_bonus = round_money(mb_row.manual_bonus) if mb_row else 0

        total_bonus = round_money(auto_bonus + manual_bonus)
        this_month_settled = sum([float(s.amount) for s in settlements if s.name == emp.name])
        total_deductions_this_month = round_money(emp_draws + emp_penalties + unpaid_deduction + this_month_settled)
        net_salary = max(0, round_money(b_salary + total_bonus + emp_rewards - total_deductions_this_month))

        rows.append({
            "name": emp.name,
            "shift": emp_shift,
            "basic_salary": round_money(b_salary),
            "draws": round_money(emp_draws),
            "loan_installment": round_money(this_month_settled),
            "penalties": round_money(emp_penalties),
            "rewards": round_money(emp_rewards),
            "unpaid_days": unpaid_days,
            "unpaid_deduction": round_money(unpaid_deduction),
            "ext_only_washes": ext_only_washes,
            "ext_int_washes": ext_int_washes,
            "night_washes": night_washes,
            "auto_bonus": round_money(auto_bonus),
            "bonus": round_money(manual_bonus),
            "total_bonus": total_bonus,
            "total_deductions": round_money(total_deductions_this_month),
            "net_salary": round_money(net_salary)
        })
    return rows, bonus_rates

@app.post("/api/payroll/lock")
def lock_month_payroll(start_date: str, end_date: str, db: Session = Depends(get_db)):
    s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
    e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
    month_key = e_d.strftime("%Y-%m")
    rows, _ = build_live_payroll_table(s_d, e_d, db)
    db.query(PayrollSnapshot).filter(PayrollSnapshot.month_key == month_key).delete()
    now_dt = datetime.utcnow()
    for r in rows:
        db.add(PayrollSnapshot(
            month_key=month_key,
            employee_name=r["name"],
            shift=r["shift"],
            basic_salary=r["basic_salary"],
            auto_bonus=r["auto_bonus"],
            manual_bonus=r["bonus"],
            rewards=r["rewards"],
            draws=r["draws"],
            loan_installment=r["loan_installment"],
            penalties=r["penalties"],
            unpaid_days=r["unpaid_days"],
            unpaid_deduction=r["unpaid_deduction"],
            night_washes=r["night_washes"],
            total_deductions=r["total_deductions"],
            net_salary=r["net_salary"],
            closed_at=now_dt
        ))
    db.commit()
    return {"status": "ok", "month_key": month_key, "count": len(rows)}

@app.delete("/api/payroll/lock")
def unlock_month_payroll(month_key: str, db: Session = Depends(get_db)):
    mk = month_key.strip()[:7]
    db.query(PayrollSnapshot).filter(PayrollSnapshot.month_key == mk).delete()
    db.commit()
    return {"status": "ok", "month_key": mk}

@app.get("/api/payroll-overview")
def get_payroll_overview(start_date: str, end_date: str, db: Session = Depends(get_db)):
    try:
        s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
        e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
        month_key = e_d.strftime("%Y-%m")
        
        employees = db.query(Employee).filter(Employee.is_active == True).order_by(Employee.id.asc()).all()
        expenses = db.query(Expense).filter(Expense.expense_date >= s_d, Expense.expense_date <= e_d).all()
        penalties = db.query(Penalty).filter(Penalty.penalty_date >= s_d, Penalty.penalty_date <= e_d).all()
        leaves = db.query(Leave).filter(Leave.leave_date >= s_d, Leave.leave_date <= e_d).all()
        settlements = db.query(Settlement).filter(Settlement.settlement_date >= s_d, Settlement.settlement_date <= e_d, Settlement.entity_type == "employee").all()

        all_loans = db.query(Expense).filter(Expense.expense_type == "سلفة").order_by(Expense.expense_date.desc(), Expense.id.desc()).all()
        all_loan_settlements = db.query(Settlement).filter(Settlement.entity_type == "employee").order_by(Settlement.settlement_date.desc(), Settlement.id.desc()).all()

        advances_overview = []
        for emp in employees:
            b_salary = float(emp.basic_salary or 0)
            daily_rate = b_salary / 30.0 if b_salary > 0 else 0
            emp_shift = getattr(emp, 'shift', "") or ""

            emp_draws = sum([float(e.amount) for e in expenses if e.person_entity == emp.name and e.expense_type == "سحوبات من المرتب"])
            emp_penalties = sum([float(p.amount) for p in penalties if p.employee_name == emp.name and (getattr(p, 'entry_type', None) or 'خصم') == 'خصم'])
            unpaid_days = len([l for l in leaves if l.employee_name == emp.name and l.leave_type == "على حسابه"])
            unpaid_deduction = unpaid_days * daily_rate

            init_loan = float(getattr(emp, 'initial_loan_debt', 0) or 0)
            emp_all_loans = [e for e in all_loans if e.person_entity == emp.name]
            emp_all_settlements = [s for s in all_loan_settlements if s.name == emp.name]
            new_loans_ever = sum([float(e.amount) for e in emp_all_loans])
            total_loan_ever = init_loan + new_loans_ever
            settled_loan_ever = sum([float(s.amount) for s in emp_all_settlements])
            current_loan_debt = max(0, round_money(total_loan_ever - settled_loan_ever))
            this_month_settled = sum([float(s.amount) for s in settlements if s.name == emp.name])
            total_deductions_this_month = emp_draws + emp_penalties + unpaid_deduction + this_month_settled
            draw_ratio = (total_deductions_this_month / b_salary * 100) if b_salary > 0 else 0
            status_color = "green" if draw_ratio <= 35 else ("yellow" if draw_ratio <= 65 else "red")

            emp_history = [{
                "id": e.id,
                "date": e.expense_date.strftime("%Y-%m-%d"), 
                "amount": round_money(e.amount), 
                "type": e.expense_type, 
                "notes": e.description or ""
            } for e in expenses if e.person_entity == emp.name and ("سلف" in e.expense_type or "سحوبات" in e.expense_type)]

            loans_history = [{
                "id": e.id,
                "date": e.expense_date.strftime("%Y-%m-%d"),
                "amount": round_money(e.amount),
                "notes": e.description or "سلفة جديدة"
            } for e in emp_all_loans]

            settlements_history = [{
                "id": s.id,
                "date": s.settlement_date.strftime("%Y-%m-%d"),
                "amount": round_money(s.amount),
                "notes": s.notes or "قسط سداد سلفة"
            } for s in emp_all_settlements]

            advances_overview.append({
                "name": emp.name, 
                "shift": emp_shift,
                "basic_salary": round_money(b_salary), 
                "initial_loan_debt": round_money(init_loan),
                "new_loans_total": round_money(new_loans_ever),
                "settled_total": round_money(settled_loan_ever),
                "monthly_draws": round_money(emp_draws),
                "loan_installment": round_money(this_month_settled), 
                "total_monthly_commitment": round_money(total_deductions_this_month), 
                "total_loan_debt": round_money(current_loan_debt), 
                "draw_ratio": int(round(draw_ratio)), 
                "status_color": status_color, 
                "last_loan_date": loans_history[0]["date"] if loans_history else "",
                "last_settlement_date": settlements_history[0]["date"] if settlements_history else "",
                "history": emp_history,
                "loans_history": loans_history,
                "settlements_history": settlements_history
            })

        snaps = db.query(PayrollSnapshot).filter(PayrollSnapshot.month_key == month_key).order_by(PayrollSnapshot.id.asc()).all()
        bonus_rates = get_bonus_rates(db)
        is_locked = len(snaps) > 0
        closed_at = ""
        if is_locked:
            closed_at = snaps[0].closed_at.strftime("%Y-%m-%d %H:%M") if snaps[0].closed_at else ""
            payroll_table = [{
                "name": s.employee_name,
                "shift": s.shift or "",
                "basic_salary": round_money(s.basic_salary),
                "draws": round_money(s.draws),
                "loan_installment": round_money(s.loan_installment),
                "penalties": round_money(s.penalties),
                "rewards": round_money(s.rewards),
                "unpaid_days": int(s.unpaid_days or 0),
                "unpaid_deduction": round_money(s.unpaid_deduction),
                "ext_only_washes": 0,
                "ext_int_washes": 0,
                "night_washes": int(s.night_washes or 0),
                "auto_bonus": round_money(s.auto_bonus),
                "bonus": round_money(s.manual_bonus),
                "total_bonus": round_money(float(s.auto_bonus or 0) + float(s.manual_bonus or 0)),
                "total_deductions": round_money(s.total_deductions),
                "net_salary": round_money(s.net_salary)
            } for s in snaps]
        else:
            payroll_table, bonus_rates = build_live_payroll_table(s_d, e_d, db)

        total_all_loans_debt = sum([a["total_loan_debt"] for a in advances_overview])
        total_all_monthly_draws = sum([a["monthly_draws"] for a in advances_overview])
        total_all_installments = sum([a["loan_installment"] for a in advances_overview])
        total_net_payroll = sum([p["net_salary"] for p in payroll_table])

        return {
            "month_key": month_key,
            "is_locked": is_locked,
            "closed_at": closed_at,
            "bonus_rates": bonus_rates,
            "advances_overview": advances_overview, 
            "payroll_table": payroll_table,
            "total_net_payroll": round_money(total_net_payroll),
            "loans_summary": {
                "total_outstanding_loans": round_money(total_all_loans_debt),
                "total_monthly_draws": round_money(total_all_monthly_draws),
                "total_monthly_installments": round_money(total_all_installments)
            }
        }
    except Exception as e:
        return {"month_key": "", "is_locked": False, "closed_at": "", "bonus_rates": {"bonus_exterior_only": 0, "bonus_exterior_interior": 0}, "advances_overview": [], "payroll_table": [], "total_net_payroll": 0, "loans_summary": {"total_outstanding_loans": 0, "total_monthly_draws": 0, "total_monthly_installments": 0}}

@app.post("/api/settlements")
def add_settlement(payload: SettlementIn, db: Session = Depends(get_db)):
    t_d = datetime.strptime(payload.settlement_date, "%Y-%m-%d").date()
    db.add(Settlement(entity_type=payload.entity_type, name=payload.name, amount=payload.amount, settlement_date=t_d, notes=payload.notes))
    db.commit()
    return {"status": "ok"}

@app.delete("/api/settlements/{item_id}")
def delete_settlement(item_id: int, db: Session = Depends(get_db)):
    db.query(Settlement).filter(Settlement.id == item_id).delete()
    db.commit()
    return {"status": "ok"}

# ==================== تقارير تفصيلية شاملة ====================

@app.get("/api/daily-report")
def get_daily_report(date_str: str, db: Session = Depends(get_db)):
    try:
        t_d = datetime.strptime(date_str, "%Y-%m-%d").date()
        summary = get_day_summary(date_str, db)
        orders = db.query(Order).filter(Order.booking_date == t_d).order_by(Order.id.asc()).all()
        expenses = db.query(Expense).filter(Expense.expense_date == t_d).order_by(Expense.id.asc()).all()
        purchases = db.query(Purchase).filter(Purchase.purchase_date == t_d).order_by(Purchase.id.asc()).all()

        done_orders = [o for o in orders if o.status == "done"]
        pending_orders = [o for o in orders if o.status == "pending"]
        cancel_orders = [o for o in orders if o.status == "cancel"]
        collected_orders = [o for o in done_orders if o.is_collected]
        pending_coll_orders = [o for o in done_orders if not o.is_collected]

        return {
            "date": date_str,
            "day": summary.get("day", {}),
            "revenue": summary.get("revenue", {}),
            "orders_summary": {
                "total": len(orders),
                "done": len(done_orders),
                "pending": len(pending_orders),
                "cancel": len(cancel_orders),
                "collected_count": len(collected_orders),
                "pending_collection_count": len(pending_coll_orders),
                "pending_collection_amount": round_money(sum([float(o.price) for o in pending_coll_orders]))
            },
            "orders": [{
                "id": o.id,
                "date": o.booking_date.strftime("%Y-%m-%d"),
                "customer_name": o.customer_name,
                "customer_phone": o.customer_phone or "",
                "area": getattr(o, 'area', None) or o.branch,
                "branch": o.branch,
                "service_type": getattr(o, 'service_type', None) or "غسيل خارجي فقط",
                "wash_type": o.wash_type or "غسلة عادية",
                "appointment_time": getattr(o, 'appointment_time', None) or "",
                "assigned_employee": o.assigned_employee or "",
                "price": round_money(o.price),
                "payment_method": o.payment_method.value if o.payment_method else "None",
                "status": o.status,
                "is_collected": o.is_collected,
                "notes": o.notes or ""
            } for o in orders],
            "expenses": [{
                "id": e.id,
                "branch": e.branch,
                "person": e.person_entity,
                "type": e.expense_type,
                "amount": round_money(e.amount),
                "notes": e.description or ""
            } for e in expenses],
            "purchases": [{
                "id": p.id,
                "branch": p.branch,
                "category": p.category,
                "amount": round_money(p.amount),
                "notes": p.description or ""
            } for p in purchases]
        }
    except Exception:
        return {"date": date_str, "day": {}, "revenue": {}, "orders_summary": {}, "orders": [], "expenses": [], "purchases": []}

@app.get("/api/company-bi")
def get_company_bi(start_date: str, end_date: str, db: Session = Depends(get_db)):
    try:
        s_d = datetime.strptime(start_date, "%Y-%m-%d").date()
        e_d = datetime.strptime(end_date, "%Y-%m-%d").date()
        month_key = e_d.strftime("%Y-%m")
        bonus_rates = get_bonus_rates(db)
        
        all_orders = db.query(Order).filter(Order.booking_date >= s_d, Order.booking_date <= e_d).all()
        collected_orders = [o for o in all_orders if o.status == "done" and o.is_collected]
        done_orders = [o for o in all_orders if o.status == "done"]
        pending_collection_orders = [o for o in all_orders if o.status == "done" and not o.is_collected]
        cancelled_orders = [o for o in all_orders if o.status == "cancel"]
        pending_orders = [o for o in all_orders if o.status == "pending"]

        cash_rev = sum([float(o.price) for o in collected_orders if o.payment_method == PaymentMethod.cash])
        insta_rev = sum([float(o.price) for o in collected_orders if o.payment_method == PaymentMethod.insta])
        orders_rev = cash_rev + insta_rev

        # الإيرادات الإضافية للشركة (اشتراكات الصبح، اشتراكات بليل، غسالات كيماوي)
        extra_revs = db.query(CompanyRevenue).filter(CompanyRevenue.revenue_date >= s_d, CompanyRevenue.revenue_date <= e_d).all()
        morning_subs_rev = sum([float(r.amount) for r in extra_revs if r.category == "اشتراكات الصبح"])
        night_subs_rev = sum([float(r.amount) for r in extra_revs if r.category == "اشتراكات بليل"])
        chemical_washes_rev = sum([float(r.amount) for r in extra_revs if r.category == "غسالات كيماوي"])
        other_extra_rev = sum([float(r.amount) for r in extra_revs if r.category not in ["اشتراكات الصبح", "اشتراكات بليل", "غسالات كيماوي"]])
        total_extra_rev = morning_subs_rev + night_subs_rev + chemical_washes_rev + other_extra_rev

        total_rev = orders_rev + total_extra_rev

        done_cash_rev = sum([float(o.price) for o in done_orders if o.payment_method == PaymentMethod.cash])
        done_insta_rev = sum([float(o.price) for o in done_orders if o.payment_method == PaymentMethod.insta])
        pending_collection_amount = sum([float(o.price) for o in pending_collection_orders])

        total_washes = len(collected_orders)
        total_done_washes = len(done_orders)
        shorouk_rev = sum([float(o.price) for o in collected_orders if normalize_branch(o.branch) == "الشروق"])
        madinaty_rev = sum([float(o.price) for o in collected_orders if normalize_branch(o.branch) == "مدينتي"])

        ext_only_total = 0
        ext_int_total = 0
        for o in done_orders:
            cat = classify_service_type(getattr(o, 'service_type', None), o.wash_type)
            if cat == "ext_int":
                ext_int_total += 1
            elif cat == "ext_only":
                ext_only_total += 1

        expenses = db.query(Expense).filter(Expense.expense_date >= s_d, Expense.expense_date <= e_d).all()
        opex_items = [e for e in expenses if e.expense_type not in ["سحوبات من المرتب", "سلفة"]]
        total_opex = sum([float(e.amount) for e in opex_items])

        total_draws_period = sum([float(e.amount) for e in expenses if e.expense_type == "سحوبات من المرتب"])
        total_loans_period = sum([float(e.amount) for e in expenses if e.expense_type == "سلفة"])

        purchases = db.query(Purchase).filter(Purchase.purchase_date >= s_d, Purchase.purchase_date <= e_d).all()
        total_purchases = sum([float(p.amount) for p in purchases])

        admin_exps = db.query(AdminExpense).filter(AdminExpense.expense_date >= s_d, AdminExpense.expense_date <= e_d).all()
        total_admin = sum([float(a.amount) for a in admin_exps])

        penalties = db.query(Penalty).filter(Penalty.penalty_date >= s_d, Penalty.penalty_date <= e_d).all()
        total_rewards_period = sum([float(p.amount) for p in penalties if (getattr(p, 'entry_type', None) or 'خصم') != 'خصم'])

        manual_bonuses = db.query(PayrollBonus).filter(PayrollBonus.month_key == month_key).all()
        mb_map = {mb.employee_name: mb for mb in manual_bonuses}
        night_logs = db.query(NightShiftLog).filter(NightShiftLog.log_date >= s_d, NightShiftLog.log_date <= e_d).all()

        snaps = db.query(PayrollSnapshot).filter(PayrollSnapshot.month_key == month_key).order_by(PayrollSnapshot.id.asc()).all()
        snap_map = {s.employee_name: s for s in snaps}
        is_locked = len(snaps) > 0

        hist_rows = db.query(EmployeeSalaryHistory).order_by(EmployeeSalaryHistory.month_key.asc(), EmployeeSalaryHistory.id.asc()).all()
        hist_by_emp = {}
        for hr in hist_rows:
            hist_by_emp.setdefault(hr.employee_name, []).append(hr)

        employees = db.query(Employee).filter(Employee.is_active == True).order_by(Employee.id.asc()).all()
        emp_obj_map = {e.name: e for e in employees}

        if is_locked:
            total_salaries_base = sum([float(s.basic_salary or 0) for s in snaps])
        else:
            total_salaries_base = 0.0
            for e in employees:
                res = resolve_emp_for_month(e, month_key, hist_by_emp)
                if res is not None:
                    total_salaries_base += res[0]

        emp_names = [s.employee_name for s in snaps] if is_locked else list(emp_obj_map.keys())
        for o in all_orders:
            n = (o.assigned_employee or "").strip()
            if n and n not in emp_names:
                emp_names.append(n)
        for nl in night_logs:
            n = (nl.employee_name or "").strip()
            if n and n not in emp_names:
                emp_names.append(n)
        emp_names = list(dict.fromkeys(emp_names))

        morning_performance = []
        night_performance = []
        employee_performance = []
        total_auto_bonuses = 0.0
        total_manual_bonuses = 0.0

        morning_done_sum = 0
        night_washes_sum = 0

        for emp_name in emp_names:
            emp_obj = emp_obj_map.get(emp_name)
            snap_row = snap_map.get(emp_name)
            if snap_row:
                emp_shift = (snap_row.shift or "")
            elif emp_obj:
                res = resolve_emp_for_month(emp_obj, month_key, hist_by_emp)
                if res is None:
                    continue
                emp_shift = res[1]
            else:
                emp_shift = ""

            mb_row = mb_map.get(emp_name)
            emp_night_logs = [nl for nl in night_logs if nl.employee_name == emp_name]
            daily_night_washes = sum([int(nl.washes_count or 0) for nl in emp_night_logs])
            daily_night_bonus = sum([float(nl.bonus_amount or 0) for nl in emp_night_logs])

            e_orders = [o for o in all_orders if (o.assigned_employee or "").strip() == emp_name]
            e_done = [o for o in e_orders if o.status == "done"]
            e_cancel = [o for o in e_orders if o.status == "cancel"]
            e_pending = [o for o in e_orders if o.status == "pending"]

            e_ext_only = 0
            e_ext_int = 0
            for o in e_done:
                cat = classify_service_type(getattr(o, 'service_type', None), o.wash_type)
                if cat == "ext_int":
                    e_ext_int += 1
                elif cat == "ext_only":
                    e_ext_only += 1

            if emp_shift == "مسائي":
                if snap_row and daily_night_washes == 0:
                    n_washes = int(snap_row.night_washes or 0)
                    n_auto_b = round_money(snap_row.auto_bonus or 0)
                    n_manual_b = round_money(snap_row.manual_bonus or 0)
                else:
                    n_washes = daily_night_washes
                    n_auto_b = round_money(daily_night_bonus)
                    n_manual_b = round_money(snap_row.manual_bonus) if snap_row else (round_money(mb_row.manual_bonus) if mb_row else 0)
                n_bonus = round_money(n_auto_b + n_manual_b)
                total_auto_bonuses += n_auto_b
                total_manual_bonuses += n_manual_b
                night_washes_sum += n_washes
                night_performance.append({
                    "name": emp_name,
                    "night_washes": n_washes,
                    "bonus": n_bonus,
                    "share_pct": 0
                })
            else:
                if snap_row:
                    e_auto_bonus = round_money(snap_row.auto_bonus or 0)
                    e_manual_bonus = round_money(snap_row.manual_bonus or 0)
                else:
                    e_auto_bonus = round_money(
                        e_ext_only * bonus_rates["bonus_exterior_only"]
                        + e_ext_int * bonus_rates["bonus_exterior_interior"]
                    ) if emp_shift == "صباحي" else 0
                    e_manual_bonus = round_money(mb_row.manual_bonus) if mb_row else 0
                total_auto_bonuses += e_auto_bonus
                total_manual_bonuses += e_manual_bonus
                morning_done_sum += len(e_done)
                row_data = {
                    "name": emp_name,
                    "shift": emp_shift or "غير محدد",
                    "total_orders": len(e_orders),
                    "done_orders": len(e_done),
                    "cancelled_orders": len(e_cancel),
                    "pending_orders": len(e_pending),
                    "ext_only_washes": e_ext_only,
                    "ext_int_washes": e_ext_int,
                    "bonus": round_money(e_auto_bonus + e_manual_bonus),
                    "share_pct": 0
                }
                if emp_shift == "صباحي" or len(e_orders) > 0:
                    morning_performance.append(row_data)
                employee_performance.append(row_data)

        for m in morning_performance:
            m["share_pct"] = int(round(m["done_orders"] / morning_done_sum * 100)) if morning_done_sum > 0 else 0
        for n in night_performance:
            n["share_pct"] = int(round(n["night_washes"] / night_washes_sum * 100)) if night_washes_sum > 0 else 0

        morning_performance.sort(key=lambda x: (x["done_orders"], x["ext_int_washes"] + x["ext_only_washes"]), reverse=True)
        night_performance.sort(key=lambda x: x["night_washes"], reverse=True)

        # Daily Trend
        daily_map = {}
        for o in all_orders:
            d_str = o.booking_date.strftime("%Y-%m-%d")
            if d_str not in daily_map:
                daily_map[d_str] = {"date": d_str, "cash": 0.0, "insta": 0.0, "extra": 0.0, "total": 0.0, "done_count": 0, "collected_count": 0}
            if o.status == "done":
                daily_map[d_str]["done_count"] += 1
                if o.is_collected:
                    daily_map[d_str]["collected_count"] += 1
                    p_val = float(o.price)
                    if o.payment_method == PaymentMethod.cash:
                        daily_map[d_str]["cash"] += p_val
                    elif o.payment_method == PaymentMethod.insta:
                        daily_map[d_str]["insta"] += p_val
                    daily_map[d_str]["total"] += p_val

        for r in extra_revs:
            d_str = r.revenue_date.strftime("%Y-%m-%d")
            if d_str not in daily_map:
                daily_map[d_str] = {"date": d_str, "cash": 0.0, "insta": 0.0, "extra": 0.0, "total": 0.0, "done_count": 0, "collected_count": 0}
            r_val = float(r.amount)
            daily_map[d_str]["extra"] += r_val
            daily_map[d_str]["total"] += r_val

        daily_trend = [
            {
                "date": k,
                "cash": round_money(v["cash"]),
                "insta": round_money(v["insta"]),
                "extra": round_money(v["extra"]),
                "total": round_money(v["total"]),
                "done_count": v["done_count"],
                "collected_count": v["collected_count"]
            }
            for k, v in sorted(daily_map.items())
        ]

        total_bonuses_rewards = round_money(total_auto_bonuses + total_manual_bonuses + total_rewards_period)
        gross_operating_profit = round_money(total_rev - total_opex - total_purchases)
        total_expenses_all = round_money(total_opex + total_purchases + total_salaries_base + total_bonuses_rewards + total_admin)
        net_company_profit = round_money(total_rev - total_expenses_all)

        cost_per_wash = round_money(total_opex / total_washes) if total_washes > 0 else 0
        profit_per_wash = round_money((orders_rev / total_washes) - cost_per_wash) if total_washes > 0 else 0
        payroll_ratio = int(round(total_salaries_base / total_rev * 100)) if total_rev > 0 else 0
        cash_pct = int(round(cash_rev / orders_rev * 100)) if orders_rev > 0 else 0
        insta_pct = int(round(insta_rev / orders_rev * 100)) if orders_rev > 0 else 0
        profit_margin = int(round(net_company_profit / total_rev * 100)) if total_rev > 0 else 0

        rev_sources = [
            ("إيرادات الأوردرات (كاش)", cash_rev),
            ("إيرادات الأوردرات (InstaPay)", insta_rev),
            ("اشتراكات الصبح", morning_subs_rev),
            ("اشتراكات بليل", night_subs_rev),
            ("غسالات كيماوي", chemical_washes_rev),
        ]
        if other_extra_rev > 0:
            rev_sources.append(("إيرادات أخرى", other_extra_rev))
        max_rev_src = max([amt for _, amt in rev_sources], default=0)
        revenues_breakdown = []
        for label, amt in rev_sources:
            revenues_breakdown.append({
                "category": label,
                "amount": round_money(amt),
                "percentage": int(round(amt / total_rev * 100)) if total_rev > 0 else 0,
                "bar_pct": int(round(amt / max_rev_src * 100)) if max_rev_src > 0 else 0
            })

        categories_summary = [
            {"label": "مصروفات التشغيل", "amount": round_money(total_opex)},
            {"label": "المشتريات والصيانة", "amount": round_money(total_purchases)},
            {"label": "الرواتب والبونص", "amount": round_money(total_salaries_base + total_bonuses_rewards)},
            {"label": "المصروفات الإدارية", "amount": round_money(total_admin)}
        ]

        all_outflows = {}
        for e in opex_items:
            key = (e.expense_type or "أخرى").strip()
            all_outflows[key] = all_outflows.get(key, 0) + float(e.amount)

        for p in purchases:
            key = (p.category or "أخرى").strip()
            all_outflows[key] = all_outflows.get(key, 0) + float(p.amount)

        for a in admin_exps:
            key = (a.category or "أخرى").strip()
            all_outflows[key] = all_outflows.get(key, 0) + float(a.amount)

        if total_salaries_base > 0:
            all_outflows["رواتب الموظفين الأساسية"] = all_outflows.get("رواتب الموظفين الأساسية", 0) + total_salaries_base
        if total_bonuses_rewards > 0:
            all_outflows["البونص والمكافآت والإضافي"] = all_outflows.get("البونص والمكافآت والإضافي", 0) + total_bonuses_rewards
        if total_loans_period > 0:
            all_outflows["سلف ممنوحة للموظفين"] = all_outflows.get("سلف ممنوحة للموظفين", 0) + total_loans_period
        if total_draws_period > 0:
            all_outflows["سحوبات دورية للموظفين"] = all_outflows.get("سحوبات دورية للموظفين", 0) + total_draws_period

        total_money_spent = sum(all_outflows.values())
        max_outflow = max(all_outflows.values(), default=0)

        outflows_list = []
        for k, v in sorted(all_outflows.items(), key=lambda x: x[1], reverse=True):
            outflows_list.append({
                "category": k,
                "amount": round_money(v),
                "percentage": int(round(v / total_money_spent * 100)) if total_money_spent > 0 else 0,
                "bar_pct": int(round(v / max_outflow * 100)) if max_outflow > 0 else 0
            })

        return {
            "kpis": {
                "total_revenue": round_money(total_rev),
                "orders_revenue": round_money(orders_rev),
                "extra_revenue": round_money(total_extra_rev),
                "morning_subs_revenue": round_money(morning_subs_rev),
                "night_subs_revenue": round_money(night_subs_rev),
                "chemical_washes_revenue": round_money(chemical_washes_rev),
                "cash_revenue": round_money(cash_rev), 
                "insta_revenue": round_money(insta_rev),
                "cash_pct": cash_pct,
                "insta_pct": insta_pct,
                "done_cash_revenue": round_money(done_cash_rev),
                "done_insta_revenue": round_money(done_insta_rev),
                "pending_collection_count": len(pending_collection_orders),
                "pending_collection_amount": round_money(pending_collection_amount),
                "shorouk_revenue": round_money(shorouk_rev), 
                "madinaty_revenue": round_money(madinaty_rev), 
                "total_orders": len(all_orders),
                "total_washes": total_washes,
                "total_done_washes": total_done_washes,
                "cancelled_orders": len(cancelled_orders),
                "pending_orders": len(pending_orders),
                "ext_only_washes": ext_only_total,
                "ext_int_washes": ext_int_total,
                "night_washes_total": night_washes_sum,
                "avg_order_value": round_money(orders_rev / total_washes) if total_washes > 0 else 0,
                "total_opex": round_money(total_opex), 
                "total_purchases": round_money(total_purchases), 
                "total_admin": round_money(total_admin),
                "total_salaries": round_money(total_salaries_base), 
                "total_bonuses_rewards": total_bonuses_rewards,
                "total_loans_given": round_money(total_loans_period),
                "total_draws_given": round_money(total_draws_period),
                "total_expenses_all": total_expenses_all,
                "total_outflows": round_money(total_money_spent),
                "gross_profit": round_money(gross_operating_profit),
                "net_profit": net_company_profit, 
                "profit_margin": profit_margin,
                "cost_per_wash": cost_per_wash, 
                "profit_per_wash": profit_per_wash,
                "payroll_ratio": payroll_ratio
            },
            "morning_performance": morning_performance,
            "night_performance": night_performance,
            "employee_performance": employee_performance,
            "categories_summary": categories_summary,
            "daily_trend": daily_trend,
            "revenues_breakdown": revenues_breakdown,
            "outflows_breakdown": outflows_list
        }
    except Exception as e:
        return {"kpis": {}, "morning_performance": [], "night_performance": [], "employee_performance": [], "categories_summary": [], "daily_trend": [], "revenues_breakdown": [], "outflows_breakdown": []}

@app.post("/api/employees")
def add_employee(name: str, salary: float = 0.0, initial_loan: float = 0.0, shift: str = "", night_washes: int = 0, night_bonus: float = 0.0, month_key: Optional[str] = None, db: Session = Depends(get_db)):
    clean_name = name.strip()
    if clean_name:
        mk = (month_key or date.today().strftime("%Y-%m")).strip()[:7]
        clean_salary = round_money(salary)
        clean_shift = shift.strip()
        db.add(Employee(
            name=clean_name,
            basic_salary=clean_salary,
            initial_loan_debt=round_money(initial_loan),
            shift=clean_shift,
            night_washes=night_washes,
            night_bonus=round_money(night_bonus),
            created_month=mk
        ))
        db.add(EmployeeSalaryHistory(
            month_key=mk,
            employee_name=clean_name,
            basic_salary=clean_salary,
            shift=clean_shift
        ))
        db.commit()
    return {"status": "ok"}

@app.put("/api/employees/{emp_id}")
def update_emp_salary(emp_id: int, salary: float, initial_loan: Optional[float] = None, shift: Optional[str] = None, night_washes: Optional[int] = None, night_bonus: Optional[float] = None, month_key: Optional[str] = None, db: Session = Depends(get_db)):
    emp = db.query(Employee).get(emp_id)
    if emp:
        cur_mk = (month_key or date.today().strftime("%Y-%m")).strip()[:7]
        prev_mk = (datetime.strptime(cur_mk + "-01", "%Y-%m-%d").date() - timedelta(days=1)).strftime("%Y-%m")
        old_salary = round_money(emp.basic_salary or 0)
        old_shift = (getattr(emp, 'shift', "") or "").strip()
        new_salary = round_money(salary)
        new_shift = shift.strip() if shift is not None else old_shift
        c_m = (getattr(emp, 'created_month', "") or "").strip()

        if (new_salary != old_salary or new_shift != old_shift) and (not c_m or c_m <= prev_mk):
            prev_hist = db.query(EmployeeSalaryHistory).filter(
                EmployeeSalaryHistory.employee_name == emp.name,
                EmployeeSalaryHistory.month_key == prev_mk
            ).first()
            if not prev_hist:
                db.add(EmployeeSalaryHistory(
                    month_key=prev_mk,
                    employee_name=emp.name,
                    basic_salary=old_salary,
                    shift=old_shift
                ))

        cur_hist = db.query(EmployeeSalaryHistory).filter(
            EmployeeSalaryHistory.employee_name == emp.name,
            EmployeeSalaryHistory.month_key == cur_mk
        ).first()
        if cur_hist:
            cur_hist.basic_salary = new_salary
            cur_hist.shift = new_shift
        else:
            db.add(EmployeeSalaryHistory(
                month_key=cur_mk,
                employee_name=emp.name,
                basic_salary=new_salary,
                shift=new_shift
            ))

        emp.basic_salary = new_salary
        if initial_loan is not None:
            emp.initial_loan_debt = round_money(initial_loan)
        if shift is not None:
            emp.shift = new_shift
        if night_washes is not None:
            emp.night_washes = int(night_washes)
        if night_bonus is not None:
            emp.night_bonus = round_money(night_bonus)
        db.commit()
    return {"status": "ok"}

@app.delete("/api/employees/{emp_id}")
def delete_employee(emp_id: int, db: Session = Depends(get_db)):
    db.query(Employee).filter(Employee.id == emp_id).delete()
    db.commit()
    return {"status": "ok"}

@app.post("/api/categories")
def add_category(name: str, db: Session = Depends(get_db)):
    clean = name.strip()
    if clean and not db.query(ExpenseCategory).filter(ExpenseCategory.name == clean).first():
        db.add(ExpenseCategory(name=clean))
        db.commit()
    return {"status": "ok"}

@app.delete("/api/categories")
def delete_category(name: str, db: Session = Depends(get_db)):
    db.query(ExpenseCategory).filter(ExpenseCategory.name == name).delete()
    db.commit()
    return {"status": "ok"}

@app.post("/api/purchase-categories")
def add_purchase_category(name: str, db: Session = Depends(get_db)):
    clean = name.strip()
    if clean and not db.query(PurchaseCategory).filter(PurchaseCategory.name == clean).first():
        db.add(PurchaseCategory(name=clean))
        db.commit()
    return {"status": "ok"}

@app.delete("/api/purchase-categories")
def delete_purchase_category(name: str, db: Session = Depends(get_db)):
    db.query(PurchaseCategory).filter(PurchaseCategory.name == name).delete()
    db.commit()
    return {"status": "ok"}

@app.post("/api/admin-categories")
def add_admin_category(name: str, db: Session = Depends(get_db)):
    clean = name.strip()
    if clean and not db.query(AdminExpenseCategory).filter(AdminExpenseCategory.name == clean).first():
        db.add(AdminExpenseCategory(name=clean))
        db.commit()
    return {"status": "ok"}

@app.delete("/api/admin-categories")
def delete_admin_category(name: str, db: Session = Depends(get_db)):
    db.query(AdminExpenseCategory).filter(AdminExpenseCategory.name == name).delete()
    db.commit()
    return {"status": "ok"}
