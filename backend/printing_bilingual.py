"""
نظام الطباعة ثنائي اللغة (عربي/إنجليزي) - إصدار جديد
يدعم الفواتير الاحترافية مثل الصورة المرجعية
"""
import os
import sys
from datetime import datetime
from typing import List, Dict, Optional

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Import from main printing module
from printing import (
    ARABIC_RESHAPER_AVAILABLE,
    BIDI_AVAILABLE,
    get_printer_name,
    send_to_printer,
    print_logo_bitmap
)

# Import helper for sqlite3.Row access
from db_helpers import safe_get

# Import Arabic libraries if available
if ARABIC_RESHAPER_AVAILABLE:
    import arabic_reshaper

if BIDI_AVAILABLE:
    from bidi.algorithm import get_display


def encode_text(text: str, force_arabic: bool = False) -> bytes:
    """
    ترميز النص - الحل النهائي المستقر
    استخدام arabic-reshaper + BiDi + CP864
    """
    if not text:
        return b''
    
    # التحقق من وجود أحرف عربية
    has_arabic = any('\u0600' <= char <= '\u06FF' for char in text)
    
    if (has_arabic or force_arabic) and ARABIC_RESHAPER_AVAILABLE and BIDI_AVAILABLE:
        try:
            # 1. تشبيك الحروف
            reshaped = arabic_reshaper.reshape(text)
            
            # 2. عكس الاتجاه (BiDi)
            processed = get_display(reshaped)
            
            # 3. ترميز CP864
            return processed.encode('cp864', errors='replace')
        except Exception as e:
            print(f"[WARNING] Arabic processing failed: {e}")
            try:
                return text.encode('cp864', errors='replace')
            except:
                return text.encode('windows-1256', errors='replace')
    else:
        # نص إنجليزي
        try:
            return text.encode('ascii', errors='replace')
        except:
            return text.encode('cp864', errors='replace')



def format_bilingual_line(arabic_text: str, english_text: str, width: int = 32) -> bytes:
    """
    تنسيق سطر ثنائي اللغة: عربي على اليمين، إنجليزي على اليسار
    
    Args:
        arabic_text: النص العربي
        english_text: النص الإنجليزي
        width: عرض السطر بالأحرف (افتراضي 32 للطابعات 58mm)
    
    Returns:
        bytes: السطر المنسق
    """
    # حساب المسافة بين النصين
    total_len = len(arabic_text) + len(english_text)
    spaces_needed = max(0, width - total_len)
    
    # تنسيق: إنجليزي + مسافات + عربي
    line = english_text + (' ' * spaces_needed) + arabic_text + '\n'
    
    return encode_text(line, force_arabic=True)


def print_bilingual_receipt(order_id: int, receipt_type: str = "customer") -> bool:
    """
    طباعة فاتورة ثنائية اللغة (عربي/إنجليزي) - مثل الصورة المرجعية
    
    Args:
        order_id: رقم الطلب
        receipt_type: نوع الفاتورة ("customer" أو "kitchen")
    
    Returns:
        bool: True إذا نجحت الطباعة
    """
    print(f"\n{'='*60}")
    print(f"🧾 طباعة فاتورة ثنائية اللغة - الطلب {order_id}")
    print(f"{'='*60}")
    
    try:
        # الحصول على اسم الطابعة
        printer_name = get_printer_name()
        if not printer_name:
            print("❌ لا توجد طابعة متاحة")
            return False
        
        # الحصول على بيانات الطلب
        from db import get_db
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()
        if not order:
            db.close()
            print(f"❌ الطلب {order_id} غير موجود")
            return False
        
        cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
        items = cursor.fetchall()
        db.close()
        
        if not items:
            print("❌ لا توجد منتجات في الطلب")
            return False
        
        # بناء الفاتورة
        # ESC/POS commands
        ESC = b'\x1B'
        GS = b'\x1D'
        
        # Commands
        reset = ESC + b'@'
        center = ESC + b'a' + b'\x01'
        left = ESC + b'a' + b'\x00'
        right = ESC + b'a' + b'\x02'
        bold_on = ESC + b'E' + b'\x01'
        bold_off = ESC + b'E' + b'\x00'
        double_height = ESC + b'!' + b'\x10'
        double_width = ESC + b'!' + b'\x20'
        double_both = ESC + b'!' + b'\x30'
        normal_size = ESC + b'!' + b'\x00'
        cut = GS + b'V' + b'\x41' + b'\x03'
        
        # CP864 (Arabic) - الأفضل لهذه الطابعة
        set_cp864 = ESC + b't' + b'\x16'
        
        # بناء الفاتورة
        receipt = reset + set_cp864
        
        # ===== اللوجو =====
        # يمكن إضافة صورة اللوجو هنا
        logo_path = os.path.join(os.path.dirname(__file__), '..', 'logo.png')
        if os.path.exists(logo_path):
            receipt += print_logo_bitmap(logo_path)
            receipt += b'\n'
        else:
            # نص اللوجو بديل
            receipt += center + double_both + bold_on
            receipt += encode_text('دوار العمده', force_arabic=True)
            receipt += b'\n'
            receipt += encode_text('DOWAR EL OMDA', force_arabic=False)
            receipt += b'\n'
            receipt += bold_off + normal_size
        
        receipt += center + b'----------------------------\n'
        
        # ===== رقم الطلب =====
        order_number = safe_get(order, "order_number", "N/A")
        receipt += center + double_height + bold_on
        receipt += encode_text(str(order_number), force_arabic=False)
        receipt += b'\n'
        receipt += bold_off + normal_size
        
        # ===== اسم الفرع =====
        branch_name_ar = 'دوار العمده - الفرع الرئيسي'
        branch_name_en = 'DOWAR EL OMDA - MAIN BRANCH'
        receipt += center + bold_on
        receipt += encode_text(branch_name_en, force_arabic=False)
        receipt += b'\n'
        receipt += encode_text(branch_name_ar, force_arabic=True)
        receipt += b'\n'
        receipt += bold_off
        
        # ===== التفاصيل (ثنائي اللغة) =====
        receipt += left
        
        # رقم الفاتورة
        invoice_num = safe_get(order, "invoice_number", order_number)
        receipt += format_bilingual_line(
            f'رقم الفاتورة: {invoice_num}',
            f'Invoice: {invoice_num}',
            width=32
        )
        
        # الطاولة أو سفري
        table_number = safe_get(order, "table_number", 0)
        if table_number and table_number > 0:
            receipt += format_bilingual_line(
                f'طاولة: {table_number}',
                f'Table: {table_number}',
                width=32
            )
        else:
            receipt += format_bilingual_line(
                'سفري',
                'Takeaway',
                width=32
            )
        
        # التاريخ والوقت
        try:
            created_at = safe_get(order, "created_at", "")
            if created_at:
                dt = datetime.fromisoformat(created_at)
                date_str = dt.strftime('%Y-%m-%d')
                time_str = dt.strftime('%I:%M %p')  # 12-hour format
                
                receipt += encode_text(f'{date_str}\n', force_arabic=False)
                receipt += encode_text(f'{time_str}\n', force_arabic=False)
        except:
            pass
        
        # الكاشير
        cashier = safe_get(order, "cashier", "كاشير")
        receipt += format_bilingual_line(
            f'كاشير: {cashier}',
            f'Cashier: {cashier}',
            width=32
        )
        
        receipt += b'--------------------------------\n'
        
        # ===== المنتجات =====
        # عنوان الجدول
        receipt += left + bold_on
        receipt += format_bilingual_line(
            'الصنف',
            'Item',
            width=20
        )
        receipt += bold_off
        
        receipt += b'--------------------------------\n'
        
        # المنتجات
        for item in items:
            product_name_ar = safe_get(item, "product_name", "")
            product_name_en = safe_get(item, "product_name_en", product_name_ar)  # إذا لم يوجد إنجليزي، استخدم العربي
            quantity = safe_get(item, "quantity", 1)
            price = float(safe_get(item, "price", 0))
            size = safe_get(item, "size", "")
            
            # اسم المنتج مع الحجم
            if size:
                product_name_ar += f' - {size}'
                product_name_en += f' - {size}'
            
            # السطر الأول: اسم المنتج (عربي/إنجليزي)
            receipt += left
            receipt += encode_text(f'{product_name_en}\n', force_arabic=False)
            receipt += encode_text(f'{product_name_ar}\n', force_arabic=True)
            
            # السطر الثاني: الكمية × السعر = الإجمالي
            item_total = quantity * price
            receipt += encode_text(f'  {quantity} x {price:.2f} = {item_total:.2f}\n', force_arabic=False)
            
            # الإضافات إن وجدت
            additions = safe_get(item, "additions", "")
            if additions:
                receipt += encode_text(f'  + {additions}\n', force_arabic=True)
        
        receipt += b'--------------------------------\n'
        
        # ===== الإجماليات =====
        receipt += left
        
        # المجموع الفرعي
        subtotal = float(safe_get(order, "total_amount", 0))
        receipt += format_bilingual_line(
            f'المجموع: {subtotal:.2f}',
            f'Subtotal: {subtotal:.2f}',
            width=32
        )
        
        # الخصم
        discount = float(safe_get(order, "discount_amount", 0))
        if discount > 0:
            receipt += format_bilingual_line(
                f'خصم: {discount:.2f}',
                f'Discount: {discount:.2f}',
                width=32
            )
        
        # الضريبة
        tax = float(safe_get(order, "tax_amount", 0))
        if tax > 0:
            receipt += format_bilingual_line(
                f'ضريبة: {tax:.2f}',
                f'Tax: {tax:.2f}',
                width=32
            )
        
        # الإجمالي النهائي
        final_total = subtotal - discount + tax
        receipt += b'================================\n'
        receipt += bold_on + double_height
        receipt += format_bilingual_line(
            f'الإجمالي: {final_total:.2f}',
            f'TOTAL: {final_total:.2f}',
            width=28
        )
        receipt += bold_off + normal_size
        receipt += b'================================\n'
        
        # ===== طريقة الدفع =====
        payment_method = safe_get(order, "payment_method", "cash")
        payment_ar = "نقدي" if payment_method == "cash" else "بطاقة"
        payment_en = "Cash" if payment_method == "cash" else "Card"
        
        receipt += format_bilingual_line(
            f'نوع الدفع: {payment_ar}',
            f'Payment: {payment_en}',
            width=32
        )
        
        receipt += b'\n'
        
        # ===== التذييل =====
        receipt += center
        receipt += encode_text('شكراً لزيارتكم\n', force_arabic=True)
        receipt += encode_text('Thank you for your visit\n', force_arabic=False)
        receipt += b'\n'
        receipt += encode_text('YOUR COFFEE, ON THE GO\n', force_arabic=False)
        receipt += b'\n'
        receipt += encode_text('Powered By Abogrida.com\n', force_arabic=False)
        
        receipt += b'\n\n'
        receipt += cut
        
        # إرسال للطابعة
        print(f"📦 حجم البيانات: {len(receipt)} bytes")
        success = send_to_printer(receipt, printer_name)
        
        if success:
            print(f"✅ تمت طباعة الفاتورة بنجاح")
        else:
            print(f"❌ فشلت طباعة الفاتورة")
        
        print(f"{'='*60}\n")
        return success
        
    except Exception as e:
        print(f"❌ خطأ في طباعة الفاتورة: {e}")
        import traceback
        traceback.print_exc()
        print(f"{'='*60}\n")
        return False


def print_bilingual_kitchen_receipt(order_id: int, new_items_only: List[Dict] = None) -> bool:
    """
    طباعة ريسيت المطبخ ثنائي اللغة (بدون أسعار)
    
    Args:
        order_id: رقم الطلب
        new_items_only: قائمة المنتجات الجديدة فقط (اختياري)
    
    Returns:
        bool: True إذا نجحت الطباعة
    """
    print(f"\n{'='*60}")
    print(f"🍳 طباعة ريسيت المطبخ - الطلب {order_id}")
    print(f"{'='*60}")
    
    try:
        # الحصول على اسم الطابعة
        printer_name = get_printer_name()
        if not printer_name:
            print("❌ لا توجد طابعة متاحة")
            return False
        
        # الحصول على بيانات الطلب
        from db import get_db
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()
        if not order:
            db.close()
            print(f"❌ الطلب {order_id} غير موجود")
            return False
        
        # المنتجات
        if new_items_only:
            items = new_items_only
        else:
            cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
            items = cursor.fetchall()
        
        db.close()
        
        if not items:
            print("❌ لا توجد منتجات")
            return False
        
        # بناء الريسيت
        ESC = b'\x1B'
        GS = b'\x1D'
        
        reset = ESC + b'@'
        center = ESC + b'a' + b'\x01'
        left = ESC + b'a' + b'\x00'
        bold_on = ESC + b'E' + b'\x01'
        bold_off = ESC + b'E' + b'\x00'
        double_both = ESC + b'!' + b'\x30'
        normal_size = ESC + b'!' + b'\x00'
        cut = GS + b'V' + b'\x41' + b'\x03'
        set_cp864 = ESC + b't' + b'\x16'
        
        receipt = reset + set_cp864
        
        # العنوان
        receipt += center + double_both + bold_on
        receipt += encode_text('المطبخ', force_arabic=True)
        receipt += b'\n'
        receipt += encode_text('KITCHEN', force_arabic=False)
        receipt += b'\n'
        receipt += bold_off + normal_size
        
        receipt += center + b'----------------------------\n'
        
        # رقم الطلب
        order_number = safe_get(order, "order_number", "N/A")
        receipt += center + double_both + bold_on
        receipt += encode_text(f'#{order_number}', force_arabic=False)
        receipt += b'\n'
        receipt += bold_off + normal_size
        
        # الطاولة أو سفري
        receipt += left
        table_number = safe_get(order, "table_number", 0)
        if table_number and table_number > 0:
            receipt += format_bilingual_line(
                f'طاولة: {table_number}',
                f'Table: {table_number}',
                width=32
            )
        else:
            receipt += format_bilingual_line(
                'سفري',
                'Takeaway',
                width=32
            )
        
        # الوقت
        try:
            created_at = safe_get(order, "created_at", "")
            if created_at:
                dt = datetime.fromisoformat(created_at)
                time_str = dt.strftime('%I:%M %p')
                receipt += encode_text(f'{time_str}\n', force_arabic=False)
        except:
            pass
        
        receipt += b'--------------------------------\n'
        
        # المنتجات
        receipt += left + bold_on
        receipt += format_bilingual_line('الصنف', 'Item', width=20)
        receipt += format_bilingual_line('كمية', 'Qty', width=20)
        receipt += bold_off
        receipt += b'--------------------------------\n'
        
        for item in items:
            product_name_ar = safe_get(item, "product_name", "")
            product_name_en = safe_get(item, "product_name_en", product_name_ar)
            quantity = safe_get(item, "quantity", 1)
            size = safe_get(item, "size", "")
            
            # اسم المنتج
            if size:
                product_name_ar += f' - {size}'
                product_name_en += f' - {size}'
            
            receipt += left + bold_on
            receipt += encode_text(f'{product_name_en}\n', force_arabic=False)
            receipt += encode_text(f'{product_name_ar}\n', force_arabic=True)
            receipt += bold_off
            
            # الكمية
            receipt += encode_text(f'  Qty: {quantity}\n', force_arabic=False)
            
            # الإضافات
            additions = safe_get(item, "additions", "")
            if additions:
                receipt += encode_text(f'  + {additions}\n', force_arabic=True)
            
            receipt += b'\n'
        
        receipt += b'--------------------------------\n'
        receipt += b'\n\n'
        receipt += cut
        
        # إرسال للطابعة
        success = send_to_printer(receipt, printer_name)
        
        if success:
            print(f"✅ تمت طباعة ريسيت المطبخ بنجاح")
        else:
            print(f"❌ فشلت طباعة ريسيت المطبخ")
        
        print(f"{'='*60}\n")
        return success
        
    except Exception as e:
        print(f"❌ خطأ في طباعة ريسيت المطبخ: {e}")
        import traceback
        traceback.print_exc()
        print(f"{'='*60}\n")
        return False
