import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime

# إعدادات الصفحة الأساسية لتكون مناسبة للموبايل والكمبيوتر
st.set_page_config(
    page_title="نظام جرد ومخزون السوبر ماركت",
    page_icon="🏪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ضبط واجهة المستخدم لتدعم الكتابة من اليمين لليسار (اللغة العربية)
st.markdown("""
    <style>
    .reportview-container .main .block-container{ max-width: 90%; }
    th, td { text-align: right !important; }
    div[data-baseweb="select"] { direction: rtl; }
    div[class*="stTextInput"] { direction: rtl; }
    div[class*="stNumberInput"] { direction: rtl; }
    .stAlert { direction: rtl; text-align: right; }
    </style>
    """, unsafe_allow_html=True)

# --- دالات قاعدة البيانات ---
def init_db():
    """إنشاء قاعدة البيانات والجداول إذا لم تكن موجودة"""
    conn = sqlite3.connect('supermarket_inventory.db')
    c = conn.cursor()
    # جدول المنتجات
    c.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT UNIQUE NOT NULL,
            category TEXT,
            quantity INTEGER DEFAULT 0,
            min_limit INTEGER DEFAULT 5
        )
    ''')
    # جدول حركة الوارد والمنصرف
    c.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT,
            trans_type TEXT,
            quantity INTEGER,
            reason TEXT,
            date_time TEXT
        )
    ''')
    conn.commit()
    conn.close()

def get_inventory():
    """جلب كل المنتجات من المخزن"""
    conn = sqlite3.connect('supermarket_inventory.db')
    df = pd.read_sql_query("SELECT id as 'كود المنتج', product_name as 'اسم المنتج', category as 'القسم', quantity as 'الكمية الحالية', min_limit as 'الحد الأدنى (النواقص)' FROM products", conn)
    conn.close()
    return df

def get_transactions():
    """جلب سجل الحركات"""
    conn = sqlite3.connect('supermarket_inventory.db')
    df = pd.read_sql_query("SELECT product_name as 'اسم المنتج', trans_type as 'نوع الحركة', quantity as 'الكمية', reason as 'السبب/البيان', date_time as 'التاريخ والوقت' FROM transactions ORDER BY id DESC", conn)
    conn.close()
    return df

# تشغيل قاعدة البيانات فوراً عند فتح التطبيق
init_db()

# --- واجهة المستخدم ---
st.title("🏪 نظام إدارة وجرد مخزون السوبر ماركت")
st.write("مرحباً بك. يمكنك من هنا إدارة الوارد، المنصرف، ومتابعة النواقص شهرياً.")
st.markdown("---")

# القائمة الجانبية للتنقل بين الأقسام
menu = ["📊 لوحة التحكم والجرد", "📥 دخول منتجات (الوارد)", "📤 خروج منتجات (المبيعات/التالف)", "📝 سجل الحركات والتقارير"]
choice = st.sidebar.selectbox("اختر القسم", menu)

# ----------------------------------------
# التبويب الأول: لوحة التحكم والجرد
# ----------------------------------------
if choice == "📊 لوحة التحكم والجرد":
    st.header("📋 حالة المخزن الحالي")
    
    df_inv = get_inventory()
    
    if df_inv.empty:
        st.warning("المخزن فارغ حالياً! اذهب إلى قسم (دخول منتجات) لإضافة أول منتج.")
    else:
        # حساب وإظهار إحصائيات سريعة في كروت فوق الجدول
        total_products = len(df_inv)
        total_items = df_inv['الكمية الحالية'].sum()
        
        # تصفية النواقص (الكمية الحالية أقل من أو تساوي الحد الأدنى)
        shortage_df = df_inv[df_inv['الكمية الحالية'] <= df_inv['الحد الأدنى (النواقص)']]
        shortage_count = len(shortage_df)
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("إجمالي عدد الأصناف", total_products)
        with col2:
            st.metric("إجمالي القطع في المخزن", total_items)
        with col3:
            st.metric("⚠️ أصناف ناقصة تحتاج طلب", shortage_count, delta_color="inverse")
            
        st.markdown("### 🛒 جميع المنتجات المسجلة")
        st.dataframe(df_inv, use_container_width=True, hide_index=True)
        
        # عرض جدول النواقص بشكل منفصل لتسهيل الشراء
        if shortage_count > 0:
            st.markdown("### 🛑 قائمة النواقص (مطلوب توفيرها فوراً)")
            st.error("المنتجات أدناه وصلت للحد الأدنى أو انتهت:")
            st.dataframe(shortage_df[['اسم المنتج', 'القسم', 'الكمية الحالية', 'الحد الأدنى (النواقص)']], use_container_width=True, hide_index=True)

# ----------------------------------------
# التبويب الثاني: دخول منتجات (الوارد)
# ----------------------------------------
elif choice == "📥 دخول منتجات (الوارد)":
    st.header("📥 إضافة منتجات جديدة أو تزويد الكمية")
    
    df_inv = get_inventory()
    existing_products = df_inv['اسم المنتج'].tolist() if not df_inv.empty else []
    
    # اختيار نوع الإضافة
    add_type = st.radio("نوع العملية:", ["إضافة كمية لمنتج موجود مسبقاً", "تسجيل صنف جديد تماماً"], horizontal=True)
    
    conn = sqlite3.connect('supermarket_inventory.db')
    c = conn.cursor()
    
    if add_type == "إضافة كمية لمنتج موجود مسبقاً":
        if not existing_products:
            st.info("لا يوجد منتجات مسجلة بعد. برجاء اختيار 'تسجيل صنف جديد تماماً'.")
        else:
            with st.form("add_existing_form"):
                p_name = st.selectbox("اختر المنتج", existing_products)
                qty_to_add = st.number_input("الكمية المضافة", min_value=1, step=1, value=1)
                submit = st.form_submit_button("تحديث الكمية وتأكيد الدخول")
                
                if submit:
                    # تحديث الكمية في جدول المنتجات
                    c.execute("UPDATE products SET quantity = quantity + ? WHERE product_name = ?", (qty_to_add, p_name))
                    # تسجيل الحركة في السجل
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    c.execute("INSERT INTO transactions (product_name, trans_type, quantity, reason, date_time) VALUES (?, 'وارد', ?, 'تزويد مخزون', ?)", (p_name, qty_to_add, now))
                    conn.commit()
                    st.success(f"تمت إضافة {qty_to_add} قطعة بنجاح إلى صنف ({p_name})")
                    
    elif add_type == "تسجيل صنف جديد تماماً":
        with st.form("add_new_form"):
            new_p_name = st.text_input("اسم المنتج الجديد (مثال: جبنة دومتي 500 جرام)")
            category = st.text_input("القسم (مثال: ألبان، منظفات، معلبات)")
            initial_qty = st.number_input("الكمية الافتتاحية الحالية", min_value=0, step=1, value=0)
            min_limit = st.number_input("حد النواقص (ينبهك إذا قل المنتج عنه)", min_value=1, step=1, value=5)
            submit = st.form_submit_button("تسجيل المنتج الجديد في النظام")
            
            if submit:
                if new_p_name.strip() == "":
                    st.error("برجاء إدخال اسم المنتج أولاً!")
                elif new_p_name in existing_products:
                    st.error("هذا المنتج مسجل بالفعل! استخدم خيار تزويد صنف موجود.")
                else:
                    # إدخال المنتج الجديد
                    c.execute("INSERT INTO products (product_name, category, quantity, min_limit) VALUES (?, ?, ?, ?)", (new_p_name, category, initial_qty, min_limit))
                    # تسجيل الحركة الافتتاحية إذا كانت الكمية أكبر من 0
                    if initial_qty > 0:
                        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        c.execute("INSERT INTO transactions (product_name, trans_type, quantity, reason, date_time) VALUES (?, 'وارد', ?, 'رصيد افتتاحى جديد', ?)", (new_p_name, initial_qty, now))
                    conn.commit()
                    st.success(f"تم تسجيل الصنف الجديد ({new_p_name}) بنجاح!")
                    
    conn.close()

# ----------------------------------------
# التبويب الثالث: خروج منتجات (المنصرف)
# ----------------------------------------
elif choice == "📤 خروج منتجات (المبيعات/التالف)":
    st.header("📤 سحب بضاعة من المخزن (مبيعات / تالف / عجز جرد)")
    
    df_inv = get_inventory()
    
    if df_inv.empty:
        st.warning("المخزن فارغ تماماً، لا يوجد بضاعة لسحبها.")
    else:
        # عمل قاموس لمعرفة الكمية المتاحة لكل منتج فوراً
        product_qty_dict = dict(zip(df_inv['اسم المنتج'], df_inv['الكمية الحالية']))
        
        with st.form("stock_out_form"):
            p_name = st.selectbox("اختر المنتج المراد سحبه", list(product_qty_dict.keys()))
            available_qty = product_qty_dict[p_name]
            
            st.info(f"الكمية المتاحة حالياً من هذا المنتج في الرفوف/المخزن هي: {available_qty} قطعة")
            
            qty_to_remove = st.number_input("الكمية المراد سحبها/بيعها", min_value=1, step=1, value=1)
            reason = st.selectbox("سبب الخروج/البيان", ["مبيعات يومية", "تالف / منتهي الصلاحية", "عجز جرد شهري", "استهلاك شخصي"])
            
            submit = st.form_submit_button("تأكيد خصم الكمية")
            
            if submit:
                if qty_to_remove > available_qty:
                    st.error(f"❌ خطأ: الكمية المطلوبة ({qty_to_remove}) أكبر من الكمية المتاحة في المخزن ({available_qty})!")
                else:
                    conn = sqlite3.connect('supermarket_inventory.db')
                    c = conn.cursor()
                    # خصم الكمية
                    c.execute("UPDATE products SET quantity = quantity - ? WHERE product_name = ?", (qty_to_remove, p_name))
                    # تسجيل الحركة
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    c.execute("INSERT INTO transactions (product_name, trans_type, quantity, reason, date_time) VALUES (?, 'منصرف', ?, ?, ?)", (p_name, qty_to_remove, reason, now))
                    conn.commit()
                    conn.close()
                    st.success(f"👍 تم بنجاح خصم {qty_to_remove} قطعة من صنف ({p_name}) بسبب: {reason}")
                    st.rerun() # لإعادة تحميل الصفحة وتحديث الكمية المتاحة أمام المستخدم

# ----------------------------------------
# التبويب الرابع: سجل الحركات والتقارير والشهر الجديد
# ----------------------------------------
elif choice == "📝 سجل الحركات والتقارير":
    st.header("📝 سجل حركة المخزن والتقارير الشهرية")
    
    df_trans = get_transactions()
    
    if df_trans.empty:
        st.info("لا توجد أي حركات وارد أو منصرف مسجلة حتى الآن.")
    else:
        st.markdown("### 📑 قائمة آخر العمليات (الوارد والمنصرف)")
        st.dataframe(df_trans, use_container_width=True, hide_index=True)
        
        # كود تحميل التقرير بصيغة CSV لفتحه على Excel
        csv = df_trans.to_csv(index=False).encode('utf-8-sig') # استخدام utf-8-sig لحماية اللغة العربية في Excel
        st.download_button(
            label="📥 تحميل سجل الحركات بالكامل كملف Excel / CSV",
            data=csv,
            file_name=f"تقرير_حركة_المخزن_{datetime.now().strftime('%Y-%m')}.csv",
            mime='text/csv',
        )
        
        st.markdown("---")
        st.markdown("### ⚠️ منطقة الإدارة والجرد الشهري الجديد")
        st.subheader("بدء شهر جديد وتصفير الحركات")
        st.write("إذا قمت بعمل جرد شامل وتريد مسح 'سجل الحركات القديمة' والبدء على نظيف مع الاحتفاظ بالبضائع والكميات الحالية في المخزن:")
        
        # زر حماية للتأكيد قبل المسح
        confirm_reset = st.checkbox("أنا متأكد أنني قمت بتحميل نسخة من التقرير وأريد تصفير سجل الحركات لبدء شهر جديد.")
        if st.button("🗑️ تصفير الحركات والبدء من جديد", disabled=not confirm_reset):
            conn = sqlite3.connect('supermarket_inventory.db')
            c = conn.cursor()
            c.execute("DELETE FROM transactions") # يمسح فقط سجل الحركة ولا يمسح البضاعة الحالية
            conn.commit()
            conn.close()
            st.success("تم تصفير سجل الحركات بنجاح وجاهز لبدء جرد شهر جديد!")
            st.rerun()
