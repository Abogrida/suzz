"""
نظام الطباعة الكامل - دوار العمده
يدعم USB printers مع التعرف التلقائي
"""
import socket
import sys
import os
import platform
import subprocess
from datetime import datetime
from typing import List, Dict, Optional

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# دعم العربية - اختياري (يعمل بدونها أيضاً)
ARABIC_RESHAPER_AVAILABLE = False
BIDI_AVAILABLE = False
try:
    import arabic_reshaper
    ARABIC_RESHAPER_AVAILABLE = True
    print("✅ تم تحميل مكتبة arabic_reshaper بنجاح")
except ImportError:
    print("⚠️ مكتبة arabic_reshaper غير مثبتة - النص العربي قد يظهر مقطعاً")
    pass

try:
    from bidi.algorithm import get_display
    BIDI_AVAILABLE = True
    print("✅ تم تحميل مكتبة python-bidi بنجاح")
except ImportError:
    print("⚠️ مكتبة python-bidi غير مثبتة - اتجاه النص قد يكون معكوساً")
    pass

def encode_arabic(text: str) -> bytes:
    """تحويل النص العربي إلى ترميز متوافق مع طابعات ESC/POS مع معالجة التشكيل والاتجاه"""
    if not text:
        return b''
    
    # معالجة النص العربي (تشبيك الحروف + اتجاه النص) - إلزامي للطباعة الصحيحة
    processed_text = text
    reshaping_used = False
    
    # التحقق من توفر المكتبات
    if not ARABIC_RESHAPER_AVAILABLE or not BIDI_AVAILABLE:
        # تحذير مرة واحدة فقط
        if not hasattr(encode_arabic, '_warned'):
            print(f"⚠️ تحذير: مكتبات معالجة العربية غير متوفرة!")
            print(f"   arabic-reshaper: {'✅' if ARABIC_RESHAPER_AVAILABLE else '❌'}")
            print(f"   python-bidi: {'✅' if BIDI_AVAILABLE else '❌'}")
            print(f"   النص سيُطبع بدون تشبيك الحروف")
            encode_arabic._warned = True
    else:
        try:
            # 1. تشبيك الحروف (Reshape) - ربط الحروف العربية بشكل صحيح
            reshaped_text = arabic_reshaper.reshape(text)
            
            # 2. تعديل الاتجاه (BiDi) - ضبط اتجاه النص من اليمين لليسار
            processed_text = get_display(reshaped_text)
            reshaping_used = True
        except Exception as e:
            # إذا فشلت المعالجة، استخدم النص الأصلي
            print(f"⚠️ تحذير: فشل معالجة النص العربي: {e}")
            processed_text = text
    
    # الترميز: إذا استخدمنا التشبيك، يجب استخدام UTF-8
    # لأن الحروف المشبكة (Arabic Presentation Forms) غير مدعومة في Windows-1256
    if reshaping_used:
        # استخدام UTF-8 للحروف المشبكة
        try:
            encoded = processed_text.encode('utf-8')
            return encoded
        except Exception as e:
            print(f"❌ خطأ في ترميز UTF-8: {e}")
            # fallback to ASCII
            encoded = processed_text.encode('ascii', errors='replace')
            return encoded
    else:
        # بدون تشبيك، استخدم Windows-1256 (الأفضل للطابعات القديمة)
        try:
            encoded = processed_text.encode('windows-1256')
            return encoded
        except (UnicodeEncodeError, LookupError) as e:
            try:
                # محاولة UTF-8 كبديل
                encoded = processed_text.encode('utf-8')
                return encoded
            except:
                # آخر حل: ASCII مع استبدال الأحرف غير المدعومة
                encoded = processed_text.encode('ascii', errors='replace')
                return encoded

def print_logo_bitmap(logo_path: str) -> bytes:
    """تحويل صورة اللوجو إلى bitmap للطباعة على ESC/POS"""
    if not PIL_AVAILABLE:
        return b''
    
    try:
        # فتح الصورة
        img = Image.open(logo_path)
        
        # تحويل إلى grayscale
        if img.mode != 'L':
            img = img.convert('L')
        
        # تحويل إلى 1-bit (monochrome) - threshold 128
        img = img.point(lambda x: 0 if x < 128 else 255, '1')
        
        # تغيير الحجم إلى عرض مناسب (58mm = 384 pixels @ 203 DPI)
        max_width = 384
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
        
        width = img.width
        height = img.height
        
        # GS v 0 command لطباعة raster image
        gs = b'\x1D'  # GS command
        bitmap_data = b''
        
        # تحويل الصورة إلى bytes - طريقة صحيحة
        pixels = list(img.getdata())
        bytes_per_line = (width + 7) // 8
        
        # طباعة الصورة سطر بسطر (24 pixels per line)
        for y in range(0, height, 24):
            line_height = min(24, height - y)
            line_data = bytearray()
            
            # تحويل كل سطر إلى bytes
            for byte_col in range(bytes_per_line):
                byte_value = 0
                for bit in range(8):
                    x = byte_col * 8 + bit
                    if x < width:
                        # قراءة 8 pixels عمودياً من كل عمود
                        for pixel_row in range(8):
                            pixel_y = y + pixel_row
                            if pixel_y < height:
                                pixel_index = pixel_y * width + x
                                if pixel_index < len(pixels):
                                    if pixels[pixel_index] == 0:  # Black pixel
                                        byte_value |= (1 << (7 - pixel_row))
                line_data.append(byte_value)
            
            # GS v 0 command: GS v 0 [xL xH yL yH] [d1...dk]
            xL = bytes_per_line & 0xFF
            xH = (bytes_per_line >> 8) & 0xFF
            yL = line_height & 0xFF
            yH = (line_height >> 8) & 0xFF
            
            bitmap_data += gs + b'v' + b'\x00' + bytes([xL, xH, yL, yH]) + bytes(line_data)
        
        return bitmap_data
    except Exception as e:
        print(f"⚠️ خطأ في تحميل اللوجو: {e}")
        import traceback
        traceback.print_exc()
        return b''

# Add backend directory to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from db import get_db

def detect_default_printer():
    """اكتشاف الطابعة الافتراضية تلقائياً"""
    try:
        system = platform.system()
        
        if system == "Windows":
            # Windows: استخدام win32print مباشرة (أفضل وأسرع)
            try:
                import win32print
                printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)
                print(f"🔍 تم العثور على {len(printers)} طابعة:")
                for printer in printers:
                    printer_name = printer[2]
                    is_default = printer[2] if win32print.GetDefaultPrinter() == printer_name else False
                    print(f"   - {printer_name} {'(افتراضي)' if is_default else ''}")
                
                # البحث عن الطابعة الافتراضية
                default_printer = win32print.GetDefaultPrinter()
                if default_printer:
                    print(f"✅ الطابعة الافتراضية: {default_printer}")
                    return default_printer
                
                # إذا لم توجد طابعة افتراضية، ابحث عن أول طابعة USB (غير PDF/OneNote/Fax)
                for printer in printers:
                    printer_name = printer[2]
                    if not any(skip in printer_name.lower() for skip in ['pdf', 'onenote', 'fax', 'xps']):
                        print(f"✅ استخدام أول طابعة USB متاحة: {printer_name}")
                        return printer_name
            except ImportError:
                print("⚠️ win32print غير متوفر - جاري استخدام wmic...")
            except Exception as e:
                print(f"⚠️ خطأ في win32print: {e} - جاري استخدام wmic...")
            
            # Windows: استخدام wmic (fallback)
            try:
                result = subprocess.run(
                    ["wmic", "printer", "where", "default=True", "get", "name"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    lines = result.stdout.strip().split('\n')
                    for line in lines:
                        line = line.strip()
                        if line and line != "Name" and not line.startswith("---"):
                            print(f"✅ تم اكتشاف الطابعة الافتراضية (wmic): {line}")
                            return line
            except Exception as e:
                print(f"⚠️ خطأ في wmic: {e}")
            
            # استخدام PowerShell (fallback)
            try:
                ps_cmd = "Get-CimInstance -ClassName Win32_Printer | Where-Object {$_.Default -eq $true} | Select-Object -ExpandProperty Name"
                result = subprocess.run(
                    ["powershell", "-Command", ps_cmd],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    printer_name = result.stdout.strip()
                    if printer_name:
                        print(f"✅ تم اكتشاف الطابعة الافتراضية (PowerShell): {printer_name}")
                        return printer_name
            except Exception as e:
                print(f"⚠️ خطأ في PowerShell: {e}")
        
        elif system == "Linux":
            try:
                result = subprocess.run(
                    ["lpstat", "-d"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    output = result.stdout.strip()
                    if ":" in output:
                        printer_name = output.split(":")[-1].strip()
                        return printer_name
            except:
                pass
        
        elif system == "Darwin":  # macOS
            try:
                result = subprocess.run(
                    ["lpstat", "-d"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    output = result.stdout.strip()
                    if ":" in output:
                        printer_name = output.split(":")[-1].strip()
                        return printer_name
            except:
                pass
        
        return None
    except Exception as e:
        print(f"خطأ في اكتشاف الطابعة: {e}")
        return None

def find_available_usb_printers():
    """البحث عن جميع الطابعات USB المتاحة (تجاهل PDF, OneNote, Fax, XPS)"""
    try:
        system = platform.system()
        if system == "Windows":
            try:
                import win32print
                printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)
                usb_printers = []
                
                # قائمة الطابعات الوهمية التي يجب تجاهلها
                virtual_printers = ['pdf', 'onenote', 'fax', 'xps', 'microsoft print to pdf', 'microsoft xps document writer']
                
                print(f"🔍 فحص {len(printers)} طابعة...")
                for printer in printers:
                    printer_name = printer[2]
                    printer_lower = printer_name.lower()
                    
                    # تجاهل الطابعات الوهمية
                    if any(vp in printer_lower for vp in virtual_printers):
                        print(f"   ⏭️ تخطي طابعة وهمية: {printer_name}")
                        continue
                    
                    # التحقق من أن الطابعة متاحة (Online) - طريقة مبسطة
                    try:
                        # محاولة فتح الطابعة - إذا نجحت، الطابعة متاحة
                        hprinter = win32print.OpenPrinter(printer_name)
                        win32print.ClosePrinter(hprinter)
                        # إذا وصلنا هنا، الطابعة متاحة
                        usb_printers.append(printer_name)
                        print(f"   ✅ طابعة متاحة: {printer_name}")
                    except Exception as e:
                        # إذا فشل، الطابعة غير متاحة
                        print(f"   ⚠️ طابعة غير متاحة: {printer_name} ({e})")
                        continue
                
                return usb_printers
            except ImportError:
                return []
            except Exception as e:
                print(f"⚠️ خطأ في البحث عن الطابعات: {e}")
                return []
        else:
            # Linux/macOS
            try:
                result = subprocess.run(
                    ["lpstat", "-p"],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    printers = []
                    for line in result.stdout.split('\n'):
                        if line.startswith('printer '):
                            printer_name = line.split()[1]
                            printers.append(printer_name)
                    return printers
            except:
                pass
        return []
    except Exception as e:
        print(f"⚠️ خطأ في البحث عن الطابعات: {e}")
        return []

def get_printer_name():
    """الحصول على اسم الطابعة - USB printer (اكتشاف تلقائي ذكي)"""
    print("🔍 جاري البحث عن الطابعة...")
    
    # أولاً: البحث عن جميع الطابعات USB المتاحة
    available_printers = find_available_usb_printers()
    
    if not available_printers:
        print("❌ لم يتم العثور على أي طابعة USB متاحة")
        print("   تأكد من:")
        print("   1. الطابعة متصلة بـ USB")
        print("   2. الطابعة معرفة على Windows")
        print("   3. الطابعة مفعلة (Online)")
        return None

    print(f"✅ تم العثور على {len(available_printers)} طابعة USB متاحة:")
    for i, printer in enumerate(available_printers, 1):
        print(f"   {i}. {printer}")
    
    # ثانياً: محاولة استخدام الطابعة المحفوظة (إذا كانت متاحة)
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = 'printer_ip'")
        result = cursor.fetchone()
        db.close()
        
        if result and result["value"]:
            saved_printer = result["value"]
            # التحقق من أن الطابعة المحفوظة موجودة فعلاً ومتاحة
            if saved_printer in available_printers:
                # التحقق مرة أخرى من أن الطابعة موجودة فعلاً - محاولة فتحها
                try:
                    import win32print
                    hprinter = win32print.OpenPrinter(saved_printer)
                    win32print.ClosePrinter(hprinter)
                    print(f"✅ استخدام الطابعة المحفوظة: {saved_printer}")
                    return saved_printer
                except:
                    print(f"⚠️ الطابعة المحفوظة '{saved_printer}' غير موجودة فعلياً - سيتم استخدام طابعة أخرى")
            else:
                print(f"⚠️ الطابعة المحفوظة '{saved_printer}' غير متاحة حالياً")
    except Exception as e:
        print(f"⚠️ خطأ في قراءة إعدادات الطابعة: {e}")
    
    # ثالثاً: استخدام الطابعة الافتراضية (إذا كانت متاحة)
    default_printer = detect_default_printer()
    if default_printer and default_printer in available_printers:
        # التحقق من أن الطابعة موجودة فعلاً
        if verify_printer_exists(default_printer):
            print(f"✅ استخدام الطابعة الافتراضية: {default_printer}")
            # حفظ اسم الطابعة في الإعدادات
            try:
                db = get_db()
                cursor = db.cursor()
                cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('printer_ip', ?)", (default_printer,))
                db.commit()
                db.close()
                print(f"✅ تم حفظ اسم الطابعة في الإعدادات: {default_printer}")
            except Exception as e:
                print(f"⚠️ خطأ في حفظ اسم الطابعة: {e}")
            return default_printer
    
    # رابعاً: استخدام أول طابعة USB متاحة
    # البحث عن أول طابعة موجودة فعلياً - محاولة فتحها وطباعة اختبار
    for printer in available_printers:
        try:
            import win32print
            hprinter = win32print.OpenPrinter(printer)
            try:
                # محاولة بدء مهمة طباعة للتحقق من أن الطابعة تعمل فعلياً
                job_info = ("Test", None, "RAW")
                job_id = win32print.StartDocPrinter(hprinter, 1, job_info)
                win32print.EndDocPrinter(hprinter)
                # إذا وصلنا هنا، الطابعة تعمل فعلياً
                selected_printer = printer
                print(f"✅ استخدام طابعة USB متاحة: {selected_printer}")
                
                # حفظ اسم الطابعة في الإعدادات
                try:
                    db = get_db()
                    cursor = db.cursor()
                    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('printer_ip', ?)", (selected_printer,))
                    db.commit()
                    db.close()
                    print(f"✅ تم حفظ اسم الطابعة في الإعدادات: {selected_printer}")
                except Exception as e:
                    print(f"⚠️ خطأ في حفظ اسم الطابعة: {e}")
                
                return selected_printer
            except Exception as e:
                print(f"   ⚠️ تخطي طابعة '{printer}' - لا تعمل: {e}")
            finally:
                win32print.ClosePrinter(hprinter)
        except Exception as e:
            print(f"   ⚠️ تخطي طابعة '{printer}' - غير موجودة: {e}")
            continue
    
    print("❌ لم يتم العثور على أي طابعة متاحة")
    return None

def verify_printer_exists(printer_name: str) -> bool:
    """التحقق من وجود الطابعة - طريقة صحيحة"""
    try:
        system = platform.system()
        if system == "Windows":
            try:
                import win32print
                # محاولة فتح الطابعة - إذا نجحت، الطابعة موجودة
                try:
                    hprinter = win32print.OpenPrinter(printer_name)
                    win32print.ClosePrinter(hprinter)
                    return True
                except:
                    return False
            except ImportError:
                return False
            except Exception:
                return False
        else:
            # Linux/macOS: استخدام lpstat
            try:
                result = subprocess.run(
                    ["lpstat", "-p", printer_name],
                    capture_output=True,
                    text=True,
                    timeout=2
                )
                return result.returncode == 0
            except:
                return False
    except:
        return False

def send_to_printer(data: bytes, printer_name: Optional[str] = None):
    """إرسال بيانات ESC/POS إلى الطابعة USB"""
    try:
        if not data or len(data) == 0:
            print("❌ خطأ: بيانات الطباعة فارغة!")
            return False
        
        if not printer_name:
            printer_name = get_printer_name()
        
        if not printer_name:
            print("❌ لا توجد طابعة محددة - لا يمكن الطباعة")
            return False
        
        print(f"📄 جاري الطباعة على: {printer_name} ({len(data)} bytes)...")
        
        system = platform.system()
        if system == "Windows":
            # Windows: استخدام win32print للطباعة RAW
            try:
                import win32print
                
                # التحقق من وجود الطابعة قبل محاولة الطباعة - محاولة فتحها مباشرة
                try:
                    test_printer = win32print.OpenPrinter(printer_name)
                    win32print.ClosePrinter(test_printer)
                except Exception as test_error:
                    error_code = getattr(test_error, 'winerror', None)
                    if error_code == 1801 or error_code == 1905:
                        print(f"❌ الطابعة '{printer_name}' غير موجودة أو تم حذفها")
                        print(f"   جرب استخدام طابعة أخرى...")
                        # محاولة استخدام طابعة أخرى
                        new_printer = get_printer_name()
                        if new_printer and new_printer != printer_name:
                            print(f"🔄 استخدام طابعة بديلة: {new_printer}")
                            printer_name = new_printer
                        else:
                            return False
                    else:
                        raise
                
                print(f"🔓 جاري فتح الطابعة: {printer_name}...")
                try:
                    hprinter = win32print.OpenPrinter(printer_name)
                except Exception as open_error:
                    error_code = getattr(open_error, 'winerror', None)
                    if error_code == 1801 or error_code == 1905:  # ERROR_INVALID_PRINTER_NAME or printer deleted
                        print(f"❌ الطابعة '{printer_name}' غير موجودة أو تم حذفها")
                        print(f"   جرب استخدام طابعة أخرى...")
                        # محاولة الحصول على طابعة أخرى
                        new_printer = get_printer_name()
                        if new_printer and new_printer != printer_name:
                            print(f"🔄 استخدام طابعة بديلة: {new_printer}")
                            printer_name = new_printer
                            hprinter = win32print.OpenPrinter(printer_name)
                        else:
                            return False
                    else:
                        raise
                
                try:
                    job_info = ("دوار العمده", None, "RAW")
                    print(f"📝 بدء مهمة الطباعة...")
                    try:
                        job_id = win32print.StartDocPrinter(hprinter, 1, job_info)
                    except Exception as doc_error:
                        error_code = getattr(doc_error, 'winerror', None)
                        if error_code == 1905:  # Printer deleted
                            print(f"❌ الطابعة '{printer_name}' تم حذفها أثناء الطباعة")
                            # حذف الطابعة من الإعدادات
                            try:
                                from db import get_db
                                db = get_db()
                                cursor = db.cursor()
                                cursor.execute("DELETE FROM settings WHERE key = 'printer_ip'")
                                db.commit()
                                db.close()
                                print(f"🗑️ تم حذف الطابعة من الإعدادات")
                            except:
                                pass
                            
                            print(f"   جرب استخدام طابعة أخرى...")
                            # البحث عن طابعة أخرى مباشرة
                            available_printers = find_available_usb_printers()
                            new_printer = None
                            for printer in available_printers:
                                if printer != printer_name:
                                    try:
                                        test_hprinter = win32print.OpenPrinter(printer)
                                        test_job_info = ("Test", None, "RAW")
                                        test_job_id = win32print.StartDocPrinter(test_hprinter, 1, test_job_info)
                                        win32print.EndDocPrinter(test_hprinter)
                                        win32print.ClosePrinter(test_hprinter)
                                        new_printer = printer
                                        break
                                    except:
                                        continue
                            
                            if new_printer:
                                print(f"🔄 استخدام طابعة بديلة: {new_printer}")
                                printer_name = new_printer
                                hprinter = win32print.OpenPrinter(printer_name)
                                job_id = win32print.StartDocPrinter(hprinter, 1, job_info)
                            else:
                                return False
                        else:
                            raise
                    try:
                        print(f"📄 بدء صفحة الطباعة...")
                        win32print.StartPagePrinter(hprinter)
                        print(f"✍️ جاري إرسال البيانات ({len(data)} bytes)...")
                        
                        # إرسال البيانات مباشرة - win32print.WritePrinter يتعامل مع bytes بشكل صحيح
                        bytes_written = win32print.WritePrinter(hprinter, data)
                        total_written = bytes_written
                        
                        win32print.EndPagePrinter(hprinter)
                        print(f"✅ تمت الطباعة بنجاح! ({total_written} bytes تم إرسالها)")
                        return True
                    except Exception as page_error:
                        print(f"❌ خطأ أثناء الطباعة: {page_error}")
                        import traceback
                        traceback.print_exc()
                        return False
                    finally:
                        win32print.EndDocPrinter(hprinter)
                        print(f"✅ تم إغلاق مهمة الطباعة")
                finally:
                    win32print.ClosePrinter(hprinter)
                    print(f"✅ تم إغلاق الطابعة")
            except ImportError as ie:
                print(f"❌ win32print غير متوفر - مطلوب للطباعة USB: {ie}")
                print("   تأكد من تثبيت pywin32: pip install pywin32")
                return False
            except Exception as e:
                print(f"❌ خطأ في الطباعة على {printer_name}: {e}")
                print(f"   نوع الخطأ: {type(e).__name__}")
                import traceback
                traceback.print_exc()
                return False
        elif system in ["Linux", "Darwin"]:
            # Linux/macOS: استخدام lp
            try:
                process = subprocess.Popen(
                    ["lp", "-d", printer_name, "-o", "raw"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                stdout, stderr = process.communicate(input=data, timeout=5)
                
                if process.returncode == 0:
                    print(f"✅ تمت الطباعة بنجاح")
                    return True
                else:
                    error_msg = stderr.decode() if stderr else 'خطأ غير معروف'
                    print(f"❌ فشلت الطباعة: {error_msg}")
                    return False
            except subprocess.TimeoutExpired:
                print(f"❌ انتهت مهلة الطباعة")
                process.kill()
                return False
            except Exception as e:
                print(f"❌ خطأ في الطباعة: {e}")
                return False
        else:
            print("❌ نظام التشغيل غير مدعوم")
            return False
    except Exception as e:
        print(f"❌ خطأ في الطباعة: {e}")
        return False

def print_kitchen_receipt(order_id: int, new_items_only: List[Dict] = None):
    """طباعة ريسيت المطبخ (بدون أسعار) - مثل الصورة الأولى"""
    print(f"\n{'='*50}")
    print(f"🍳 جاري طباعة ريسيت المطبخ للطلب {order_id}...")
    print(f"{'='*50}")
    
    try:
        printer_name = get_printer_name()
        if not printer_name:
            print("❌ لا توجد طابعة محددة - لا يمكن الطباعة")
            print("   جرب:")
            print("   1. التحقق من اتصال الطابعة بـ USB")
            print("   2. التحقق من أن الطابعة معرفة على Windows")
            print("   3. التحقق من أن الطابعة مفعلة (Online)")
            return False
        
        print(f"✅ الطابعة جاهزة: {printer_name}")
    except Exception as e:
        print(f"❌ خطأ في اكتشاف الطابعة: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    order = cursor.fetchone()
    if not order:
        db.close()
        return False
    
    # إذا كانت هناك منتجات جديدة فقط، استخدمها
    if new_items_only:
        items = new_items_only
    else:
        cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
        items = cursor.fetchall()
    
    db.close()
    
    if not items:
        return False
    
    try:
        # ESC/POS commands
        esc_pos = b'\x1B'
        reset = esc_pos + b'@'
        center = esc_pos + b'a' + b'\x01'
        left = esc_pos + b'a' + b'\x00'
        bold = esc_pos + b'E' + b'\x01'
        bold_off = esc_pos + b'E' + b'\x00'
        cut = b'\x1D' + b'V' + b'\x41' + b'\x03'
        
        # بناء الريسيت - صغير بدون أسعار (مثل الصورة الأولى)
        receipt = reset
        
        # تفعيل دعم UTF-8 للحروف العربية المشبكة
        # ESC t n = Select character code table
        # 0 = PC437 (USA), 16 = WPC1252, 21 = WPC1256 (Arabic), 255 = UTF-8
        # نستخدم UTF-8 لدعم الحروف المشبكة (Arabic Presentation Forms)
        receipt += esc_pos + b't' + b'\xFF'  # 0xFF = 255 = UTF-8
        
        receipt += center + bold + encode_arabic('دوار العمده\n') + bold_off
        receipt += center + b'---\n'
        
        # رقم الطلب
        order_number = order["order_number"] if "order_number" in order.keys() else "N/A"
        receipt += left + bold + encode_arabic(f'طلب رقم: {order_number}\n') + bold_off
        
        # الموقع (سفری أو طاولة)
        table_number = order["table_number"] if "table_number" in order.keys() else 0
        if table_number and table_number > 0:
            receipt += left + encode_arabic(f'طاولة: {table_number}\n')
        else:
            receipt += left + encode_arabic('سفری\n')
        
        receipt += left + b'---\n'
        
        # جدول المنتجات: الصنف | كمية
        receipt += left + bold + encode_arabic('الصنف') + b'  ' + encode_arabic('كمية\n') + bold_off
        receipt += left + b'---\n'
        
        for item in items:
            # اسم المنتج مع الحجم إن وجد
            if hasattr(item, 'get'):
                product_name = item.get("product_name") or ""
                size = item.get("size")
                quantity = item.get("quantity", 1)
                additions = item.get("additions")
            else:
                product_name = item["product_name"] if "product_name" in item.keys() else ""
                size = item["size"] if "size" in item.keys() and item["size"] else None
                quantity = item["quantity"] if "quantity" in item.keys() else 1
                additions = item["additions"] if "additions" in item.keys() and item["additions"] else None
            
            if size:
                product_name += f' - {size}'
            
            # تنسيق: اسم المنتج ثم الكمية
            receipt += left + encode_arabic(f'{product_name}\n')
            receipt += left + encode_arabic(f'  {quantity}\n')
            
            # إضافة الإضافات إن وجدت
            if additions:
                additions_list = additions.split(",") if isinstance(additions, str) else []
                if additions_list:
                    additions_text = ", ".join([a.strip() for a in additions_list])
                    receipt += left + encode_arabic(f'  + {additions_text}\n')
        
        receipt += left + b'---\n'
        receipt += cut
        
        # إرسال للطابعة
        print(f"📦 حجم البيانات: {len(receipt)} bytes")
        print(f"🖨️ جاري إرسال البيانات للطابعة: {printer_name}...")
        
        success = send_to_printer(receipt, printer_name)
        
        if success:
            print(f"✅ تمت طباعة ريسيت المطبخ بنجاح للطلب {order_id}")
        else:
            print(f"❌ فشلت طباعة ريسيت المطبخ للطلب {order_id}")
        
        print(f"{'='*50}\n")
        return success
    except Exception as e:
        print(f"❌ خطأ في طباعة ريسيت المطبخ: {e}")
        import traceback
        traceback.print_exc()
        print(f"{'='*50}\n")
        return False

def print_customer_invoice(order_id: int):
    """طباعة فاتورة العميل (بأسعار) - مثل الصورة الثانية مع اللوجو"""
    print(f"🧾 جاري طباعة فاتورة العميل للطلب {order_id}...")
    
    printer_name = get_printer_name()
    if not printer_name:
        print("❌ لا توجد طابعة محددة")
        return False
    
    db = get_db()
    cursor = db.cursor()
    
    # الحصول على بيانات الفاتورة
    cursor.execute("""
        SELECT i.*, o.order_number, o.table_number, o.customer_name, o.customer_phone,
               o.created_at as order_created_at
        FROM invoices i
        JOIN orders o ON i.order_id = o.id
        WHERE i.order_id = ?
    """, (order_id,))
    invoice = cursor.fetchone()
    
    if not invoice:
        # استخدام بيانات الطلب إذا لم توجد فاتورة
        cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        order = cursor.fetchone()
        if not order:
            db.close()
            print(f"❌ الطلب {order_id} غير موجود")
            return False
        
        # Handle both dict and Row access
        if hasattr(order, 'get'):
            invoice = {
                "invoice_number": order.get("invoice_number") or str(order.get("order_number", "N/A")),
                "order_number": order.get("order_number"),
                "table_number": order.get("table_number") or 0,
                "customer_name": order.get("customer_name"),
                "customer_phone": order.get("customer_phone"),
                "total_amount": float(order.get("total_amount", 0)),
                "discount_amount": float(order.get("discount_amount") or 0),
                "tax_amount": float(order.get("tax_amount") or 0),
                "vat_amount": float(order.get("vat_amount") or 0),
                "payment_method": "cash",
                "branch": order.get("branch") or "الفرع الرئيسي",
                "cashier": order.get("cashier") or "كاشير",
                "created_at": order.get("created_at", "")
            }
        else:
            invoice = {
                "invoice_number": order["invoice_number"] if "invoice_number" in order.keys() and order["invoice_number"] else str(order["order_number"] if "order_number" in order.keys() else "N/A"),
                "order_number": order["order_number"] if "order_number" in order.keys() else None,
                "table_number": order["table_number"] if "table_number" in order.keys() and order["table_number"] else 0,
                "customer_name": order["customer_name"] if "customer_name" in order.keys() and order["customer_name"] else None,
                "customer_phone": order["customer_phone"] if "customer_phone" in order.keys() and order["customer_phone"] else None,
                "total_amount": float(order["total_amount"]) if "total_amount" in order.keys() else 0.0,
                "discount_amount": float(order["discount_amount"]) if "discount_amount" in order.keys() and order["discount_amount"] else 0.0,
                "tax_amount": float(order["tax_amount"]) if "tax_amount" in order.keys() and order["tax_amount"] else 0.0,
                "vat_amount": float(order["vat_amount"]) if "vat_amount" in order.keys() and order["vat_amount"] else 0.0,
            "payment_method": "cash",
                "branch": order["branch"] if "branch" in order.keys() and order["branch"] else "الفرع الرئيسي",
                "cashier": order["cashier"] if "cashier" in order.keys() and order["cashier"] else "كاشير",
                "created_at": order["created_at"] if "created_at" in order.keys() else ""
        }
    
    cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
    items = cursor.fetchall()
    db.close()
    
    if not items:
        return False
    
    try:
        # ESC/POS commands
        esc_pos = b'\x1B'
        reset = esc_pos + b'@'
        center = esc_pos + b'a' + b'\x01'
        left = esc_pos + b'a' + b'\x00'
        bold = esc_pos + b'E' + b'\x01'
        bold_off = esc_pos + b'E' + b'\x00'
        double_height = esc_pos + b'!' + b'\x10'
        normal_height = esc_pos + b'!' + b'\x00'
        cut = b'\x1D' + b'V' + b'\x41' + b'\x03'
        
        # تحليل التاريخ والوقت
        try:
            # Handle both dict and Row access
            if hasattr(invoice, 'get'):
                created_at = invoice.get("created_at") or invoice.get("order_created_at", "")
            else:
                created_at = invoice.get("created_at") if "created_at" in invoice.keys() else (invoice.get("order_created_at") if "order_created_at" in invoice.keys() else "")
            
            if isinstance(created_at, str) and created_at:
                # Try to parse the date
                try:
                    dt = datetime.strptime(created_at.split('.')[0], '%Y-%m-%d %H:%M:%S')
                except:
                    dt = datetime.now()
            else:
                dt = datetime.now()
        except Exception as e:
            print(f"⚠️ خطأ في تحليل التاريخ: {e}")
            dt = datetime.now()
        
        date_str = dt.strftime('%Y-%m-%d')
        time_str = dt.strftime('%I:%M %p').replace('AM', 'ص').replace('PM', 'م')
        
        # بناء الفاتورة - كاملة مع اللوجو (مثل الصورة الثانية)
        invoice_data = reset
        
        # تفعيل دعم UTF-8 للحروف العربية المشبكة
        # ESC t n = Select character code table (255 = UTF-8)
        invoice_data += esc_pos + b't' + b'\xFF'  # UTF-8
        
        # الرأس - كتابة "دوار العمده" بخط كبير
        invoice_data += center
        invoice_data += esc_pos + b'!' + b'\x30'  # Double width + Double height + Bold
        invoice_data += bold
        invoice_data += encode_arabic('دوار العمده')
        invoice_data += b'\n'
        invoice_data += esc_pos + b'!' + b'\x00'  # Normal size
        invoice_data += bold_off
        
        invoice_data += center + b'---\n'
        invoice_data += b'\n'  # سطر فارغ بعد اللوجو
        
        # رقم الفاتورة
        if hasattr(invoice, 'get'):
            inv_num = invoice.get("invoice_number") or "N/A"
            cashier_name = invoice.get("cashier") or "كاشير"
            table_num = invoice.get("table_number") or 0
        else:
            inv_num = invoice["invoice_number"] if "invoice_number" in invoice.keys() and invoice["invoice_number"] else "N/A"
            cashier_name = invoice["cashier"] if "cashier" in invoice.keys() and invoice["cashier"] else "كاشير"
            table_num = invoice["table_number"] if "table_number" in invoice.keys() and invoice["table_number"] else 0
        
        # التنسيق مثل الفاتورة الثانية - كل شيء منظم
        invoice_data += left + encode_arabic('رقم الفاتورة: ') + encode_arabic(f'{inv_num}\n')
        invoice_data += left + encode_arabic('كاشير: ') + encode_arabic(f'{cashier_name}\n')
        
        # الموقع (سفری أو طاولة)
        location = "سفری"
        if table_num and table_num > 0:
            location = f"طاولة {table_num}"
        invoice_data += left + encode_arabic(f'- {location}\n')
        invoice_data += left + b'---\n'
        
        # جدول المنتجات: الصنف | كمية | السعر (مثل الفاتورة الثانية)
        for item in items:
            if hasattr(item, 'get'):
                product_name = item.get("product_name", "")
                size = item.get("size")
                quantity = item.get("quantity", 1)
                price = float(item.get("total", 0))
                additions = item.get("additions")
            else:
                product_name = item["product_name"] if "product_name" in item.keys() else ""
                size = item["size"] if "size" in item.keys() and item["size"] else None
                quantity = item["quantity"] if "quantity" in item.keys() else 1
                price = float(item["total"]) if "total" in item.keys() else 0.0
                additions = item["additions"] if "additions" in item.keys() and item["additions"] else None
            
            if size:
                product_name += f' - {size}'
            
            # تنسيق منظم: اسم المنتج في سطر، الكمية والسعر في سطر آخر (مثل الفاتورة الثانية)
            invoice_data += left + encode_arabic(f'{product_name}\n')
            # الكمية والسعر في نفس السطر (مثل الفاتورة الثانية)
            invoice_data += left + encode_arabic(f'{quantity}  {price:.2f}\n')
            
            # إضافة الإضافات إن وجدت
            if additions:
                additions_list = additions.split(",") if isinstance(additions, str) else []
                if additions_list:
                    additions_text = ", ".join([a.strip() for a in additions_list])
                    invoice_data += left + encode_arabic(f'  + {additions_text}\n')
        
        invoice_data += left + b'---\n'
        
        # التاريخ والوقت (في اليسار مثل الفاتورة الثانية)
        invoice_data += left + encode_arabic(f'{date_str}\n')
        invoice_data += left + encode_arabic(f'{time_str}\n')
        invoice_data += left + encode_arabic('نهائی\n')
        invoice_data += left + b'---\n'
        
        # حساب الإجماليات
        subtotal = sum(float(item["total"] if "total" in item.keys() else (item.get("total", 0) if hasattr(item, 'get') else 0)) for item in items)
        
        # Handle both dict and Row access for invoice
        if hasattr(invoice, 'get'):
            discount = float(invoice.get("discount_amount") or 0)
            tax = float(invoice.get("tax_amount") or 0)
            vat = float(invoice.get("vat_amount") or 0)
            total_amount = float(invoice.get("total_amount") or subtotal)
            payment_method = invoice.get("payment_method") or "cash"
        else:
            discount = float(invoice["discount_amount"]) if "discount_amount" in invoice.keys() and invoice["discount_amount"] else 0.0
            tax = float(invoice["tax_amount"]) if "tax_amount" in invoice.keys() and invoice["tax_amount"] else 0.0
            vat = float(invoice["vat_amount"]) if "vat_amount" in invoice.keys() and invoice["vat_amount"] else 0.0
            total_amount = float(invoice["total_amount"]) if "total_amount" in invoice.keys() and invoice["total_amount"] else subtotal
            payment_method = invoice["payment_method"] if "payment_method" in invoice.keys() and invoice["payment_method"] else "cash"
        
        # الملخص (مثل الفاتورة الثانية - منظم)
        invoice_data += left + encode_arabic('المجموع: ') + encode_arabic(f'{subtotal:.2f}\n')
        if discount > 0:
            invoice_data += left + encode_arabic('خصم: ') + encode_arabic(f'{discount:.2f}\n')
        if tax > 0:
            invoice_data += left + encode_arabic('ضريبة: ') + encode_arabic(f'{tax:.2f}\n')
        if vat > 0:
            invoice_data += left + encode_arabic('ق.م: ') + encode_arabic(f'{vat:.2f}\n')
        
        invoice_data += left + bold + encode_arabic('المبلغ المطلوب ') + encode_arabic(f'{total_amount:.2f}\n') + bold_off
        invoice_data += left + b'---\n'
        
        # طريقة الدفع (مثل الفاتورة الثانية)
        payment_text = "نقدي" if payment_method == "cash" else payment_method
        invoice_data += left + encode_arabic('نوع الدفع: ') + encode_arabic(f'{payment_text}\n')
        invoice_data += left + encode_arabic(f'{payment_text}: ') + encode_arabic(f'{total_amount:.2f}\n')
        
        invoice_data += left + b'---\n'
        
        # التذييل
        invoice_data += center + b'YOUR COFFEE, ON THE GO\n'
        invoice_data += center + b'Powered By Abogrida.com\n'
        
        invoice_data += cut
        
        # إرسال للطابعة
        return send_to_printer(invoice_data, printer_name)
    except Exception as e:
        print(f"خطأ في طباعة الفاتورة: {e}")
        import traceback
        traceback.print_exc()
        return False

def print_shift_report(shift_id: int):
    """طباعة تقرير الشيفت - مثل الصورة الثالثة"""
    print(f"📊 جاري طباعة تقرير الشيفت {shift_id}...")
    
    printer_name = get_printer_name()
    if not printer_name:
        print("❌ لا توجد طابعة محددة")
        return False
    
    db = get_db()
    cursor = db.cursor()
    
    # الحصول على بيانات الشيفت
    cursor.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,))
    shift = cursor.fetchone()
    if not shift:
        db.close()
        return False
    
    # الحصول على الفواتير والطلبات
    cursor.execute("SELECT * FROM invoices WHERE shift_id = ?", (shift_id,))
    invoices = cursor.fetchall()
    
    cursor.execute("SELECT * FROM orders WHERE shift_id = ?", (shift_id,))
    orders = cursor.fetchall()
    
    # حساب المبالغ
    total_cash = 0
    total_card = 0
    for inv in invoices:
        payment_method = inv.get("payment_method") or "cash"
        amount = float(inv.get("net_amount") or inv.get("total_amount") or 0)
        if payment_method == "cash":
            total_cash += amount
        elif payment_method == "card":
            total_card += amount
        elif payment_method and payment_method.startswith("mixed_"):
            # معالجة الدفع المختلط
            import re
            match = re.search(r'mixed_cash_(\d+(?:\.\d+)?)_card_(\d+(?:\.\d+)?)', payment_method)
            if match:
                total_cash += float(match.group(1))
                total_card += float(match.group(2))
    
    # الحصول على تفاصيل المنتجات المباعة
    cursor.execute("""
        SELECT oi.product_name, SUM(oi.quantity) as total_quantity, SUM(oi.total) as total_revenue
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.id
        WHERE o.shift_id = ? AND o.status = 'completed'
        GROUP BY oi.product_name
        ORDER BY total_revenue DESC
    """, (shift_id,))
    products = cursor.fetchall()
    
    db.close()
    
    try:
        # ESC/POS commands
        esc_pos = b'\x1B'
        reset = esc_pos + b'@'
        center = esc_pos + b'a' + b'\x01'
        left = esc_pos + b'a' + b'\x00'
        bold = esc_pos + b'E' + b'\x01'
        bold_off = esc_pos + b'E' + b'\x00'
        double_height = esc_pos + b'!' + b'\x10'
        normal_height = esc_pos + b'!' + b'\x00'
        cut = b'\x1D' + b'V' + b'\x41' + b'\x03'
        
        # بناء التقرير - مثل الصورة الثالثة
        report = reset
        
        # تفعيل دعم UTF-8 للحروف العربية المشبكة
        # ESC t n = Select character code table (255 = UTF-8)
        report += esc_pos + b't' + b'\xFF'  # UTF-8
        
        # الرأس
        report += center + bold + double_height + encode_arabic('ملخص الوردية\n') + normal_height + bold_off
        report += center + bold + encode_arabic(f'الوردية {shift.get("shift_name") or ""}\n') + bold_off
        report += center + b'---\n'
        
        # رقم الوردية
        shift_num = shift.get("shift_number") or 1
        report += left + encode_arabic('رقم الوردية: ') + bold + encode_arabic(f'{shift_num}\n') + bold_off
        
        # التواريخ والأوقات
        try:
            opened_at = datetime.strptime(shift["opened_at"].split('.')[0], '%Y-%m-%d %H:%M:%S')
            opened_date = opened_at.strftime('%d-%m-%Y')
            opened_time = opened_at.strftime('%I:%M %p').replace('AM', 'ص').replace('PM', 'م')
        except:
            opened_date = ""
            opened_time = ""
        
        if shift.get("closed_at"):
            try:
                closed_at = datetime.strptime(shift["closed_at"].split('.')[0], '%Y-%m-%d %H:%M:%S')
                closed_date = closed_at.strftime('%d-%m-%Y')
                closed_time = closed_at.strftime('%I:%M %p').replace('AM', 'ص').replace('PM', 'م')
            except:
                closed_date = opened_date
                closed_time = ""
        else:
            closed_date = opened_date
            closed_time = ""
        
        report += left + encode_arabic(f'من {opened_date} {opened_time}\n')
        report += left + encode_arabic(f'الى {closed_date} {closed_time}\n')
        
        # الكاشير والفرع
        report += left + encode_arabic(f'الكاشير: {shift.get("opened_by") or "كاشير"}\n')
        report += left + encode_arabic('الفرع: الفرع الرئيسي\n')
        report += left + b'---\n'
        
        # المبيعات
        report += left + bold + encode_arabic('المبيعات\n') + bold_off
        order_count = len(orders)
        total_revenue = float(shift.get("total_revenue") or 0)
        report += left + encode_arabic(f'العدد: {order_count}\n')
        report += left + encode_arabic(f'الاجمالي: {total_revenue:.2f}\n')
        report += left + encode_arabic(f'نقدي: {total_cash:.2f}\n')
        report += left + encode_arabic(f'بطاقة: {total_card:.2f}\n')
        report += left + encode_arabic('اجل: 0.00\n')
        report += left + encode_arabic('ضريبة التبغ: 0.00\n')
        report += left + encode_arabic('رسوم التوصيل: 0.00\n')
        report += left + encode_arabic('الخصم: 0.00\n')
        report += left + b'---\n'
        
        # العهدة (Cashier Accountability)
        report += left + bold + encode_arabic('العهدة\n') + bold_off
        cash_expected = float(shift.get("cash_expected") or total_cash)
        cash_drawer = float(shift.get("cash_drawer_amount") or 0)
        cash_difference = float(shift.get("cash_difference") or 0)
        
        report += left + encode_arabic('إجمالي الصرف: 0.00\n')
        report += left + encode_arabic('إجمالي القبض: 0.00\n')
        report += left + encode_arabic(f'مبيعات نقدي: {total_cash:.2f}\n')
        report += left + encode_arabic(f'صافي المبلغ: {total_cash:.2f}\n')
        report += left + encode_arabic(f'نقدية الكاشير: {cash_drawer:.2f}\n')
        
        if cash_difference >= 0:
            report += left + encode_arabic(f'فرق النقدية: زيادة {cash_difference:.2f}\n')
        else:
            report += left + encode_arabic(f'فرق النقدية: عجز {abs(cash_difference):.2f}\n')
        
        report += left + encode_arabic(f'مبيعات بطاقة: {total_card:.2f}\n')
        report += left + encode_arabic('جهاز المدفوعات: 0.00\n')
        report += left + encode_arabic('فرق جهاز المدفوعات: 0.00\n')
        report += left + encode_arabic('اكرامية نقدي: 0.00\n')
        report += left + encode_arabic('اكرامية بطاقة: 0.00\n')
        report += left + b'---\n'
        
        # الفئات (Categories) - تجميع حسب الفئات
        if products:
            # تجميع المنتجات حسب الفئات
            from collections import defaultdict
            categories_dict = defaultdict(lambda: {"quantity": 0, "revenue": 0.0})
            
            for product in products:
                product_name = product.get("product_name") or (product["product_name"] if "product_name" in product.keys() else "")
                quantity = product.get("total_quantity") or (product["total_quantity"] if "total_quantity" in product.keys() else 0)
                revenue = float(product.get("total_revenue") or (product["total_revenue"] if "total_revenue" in product.keys() else 0))
                
                # تحديد الفئة من اسم المنتج أو استخدام فئة عامة
                category = "OTHER"
                if any(word in product_name.upper() for word in ["COFFEE", "قهوة", "كوفي"]):
                    category = "COFFEE"
                elif any(word in product_name.upper() for word in ["TEA", "شاي", "TEA"]):
                    category = "TEA & HERBS"
                elif any(word in product_name.upper() for word in ["ADDITION", "إضافة", "اضافة"]):
                    category = "ADDITIONS"
                elif any(word in product_name.upper() for word in ["HOT", "ساخن", "مشروب"]):
                    category = "HOT BEVERAGES"
                
                categories_dict[category]["quantity"] += quantity
                categories_dict[category]["revenue"] += revenue
            
            report += left + bold + encode_arabic('الفئات\n') + bold_off
            for category, data in sorted(categories_dict.items()):
                report += left + encode_arabic(f'{category}: {data["quantity"]}  {data["revenue"]:.2f}\n')
            report += left + b'---\n'
        
        # المرتجع
        report += left + bold + encode_arabic('مرتجع\n') + bold_off
        report += left + encode_arabic('مرتجع الفواتير: 0\n')
        report += left + encode_arabic('مرتجع اصناف من فاتورة: 0\n')
        report += left + b'---\n'
        
        # التذييل
        report += center + b'Powered By Abogrida.com\n'
        
        report += cut
        
        # إرسال للطابعة
        return send_to_printer(report, printer_name)
    except Exception as e:
        print(f"خطأ في طباعة تقرير الشيفت: {e}")
        import traceback
        traceback.print_exc()
        return False
"""
نظام الطباعة ثنائي اللغة (عربي/إنجليزي) - إصدار جديد
يدعم الفواتير الاحترافية مثل الصورة المرجعية
"""

def encode_text(text: str, force_arabic: bool = False) -> bytes:
    """
    ترميز النص - يدعم العربي والإنجليزي والأرقام
    
    Args:
        text: النص المراد ترميزه
        force_arabic: إذا كان True، يفرض معالجة النص كعربي (تشبيك + اتجاه)
    
    Returns:
        bytes: النص المُرمّز بـ UTF-8
    """
    if not text:
        return b''
    
    # التحقق من وجود أحرف عربية في النص
    has_arabic = any('\u0600' <= char <= '\u06FF' for char in text)
    
    # إذا كان النص يحتوي على عربي أو force_arabic = True
    if (has_arabic or force_arabic) and ARABIC_RESHAPER_AVAILABLE and BIDI_AVAILABLE:
        try:
            # 1. تشبيك الحروف العربية
            reshaped = arabic_reshaper.reshape(text)
            # 2. تعديل الاتجاه
            processed = get_display(reshaped)
            # 3. ترميز UTF-8
            return processed.encode('utf-8')
        except Exception as e:
            print(f"⚠️ خطأ في معالجة النص العربي: {e}")
            return text.encode('utf-8', errors='replace')
    else:
        # نص إنجليزي أو أرقام - ترميز مباشر
        return text.encode('utf-8', errors='replace')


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
        
        # تفعيل UTF-8
        set_utf8 = ESC + b't' + b'\xFF'
        
        # بناء الفاتورة
        receipt = reset + set_utf8
        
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
        order_number = order.get("order_number", "N/A")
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
        invoice_num = order.get("invoice_number", order_number)
        receipt += format_bilingual_line(
            f'رقم الفاتورة: {invoice_num}',
            f'Invoice: {invoice_num}',
            width=32
        )
        
        # الطاولة أو سفري
        table_number = order.get("table_number", 0)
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
            created_at = order.get("created_at", "")
            if created_at:
                dt = datetime.fromisoformat(created_at)
                date_str = dt.strftime('%Y-%m-%d')
                time_str = dt.strftime('%I:%M %p')  # 12-hour format
                
                receipt += encode_text(f'{date_str}\n', force_arabic=False)
                receipt += encode_text(f'{time_str}\n', force_arabic=False)
        except:
            pass
        
        # الكاشير
        cashier = order.get("cashier", "كاشير")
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
            product_name_ar = item.get("product_name", "")
            product_name_en = item.get("product_name_en", product_name_ar)  # إذا لم يوجد إنجليزي، استخدم العربي
            quantity = item.get("quantity", 1)
            price = float(item.get("price", 0))
            size = item.get("size", "")
            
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
            additions = item.get("additions", "")
            if additions:
                receipt += encode_text(f'  + {additions}\n', force_arabic=True)
        
        receipt += b'--------------------------------\n'
        
        # ===== الإجماليات =====
        receipt += left
        
        # المجموع الفرعي
        subtotal = float(order.get("total_amount", 0))
        receipt += format_bilingual_line(
            f'المجموع: {subtotal:.2f}',
            f'Subtotal: {subtotal:.2f}',
            width=32
        )
        
        # الخصم
        discount = float(order.get("discount_amount", 0))
        if discount > 0:
            receipt += format_bilingual_line(
                f'خصم: {discount:.2f}',
                f'Discount: {discount:.2f}',
                width=32
            )
        
        # الضريبة
        tax = float(order.get("tax_amount", 0))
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
        payment_method = order.get("payment_method", "cash")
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
        set_utf8 = ESC + b't' + b'\xFF'
        
        receipt = reset + set_utf8
        
        # العنوان
        receipt += center + double_both + bold_on
        receipt += encode_text('المطبخ', force_arabic=True)
        receipt += b'\n'
        receipt += encode_text('KITCHEN', force_arabic=False)
        receipt += b'\n'
        receipt += bold_off + normal_size
        
        receipt += center + b'----------------------------\n'
        
        # رقم الطلب
        order_number = order.get("order_number", "N/A")
        receipt += center + double_both + bold_on
        receipt += encode_text(f'#{order_number}', force_arabic=False)
        receipt += b'\n'
        receipt += bold_off + normal_size
        
        # الطاولة أو سفري
        receipt += left
        table_number = order.get("table_number", 0)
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
            created_at = order.get("created_at", "")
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
            product_name_ar = item.get("product_name", "")
            product_name_en = item.get("product_name_en", product_name_ar)
            quantity = item.get("quantity", 1)
            size = item.get("size", "")
            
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
            additions = item.get("additions", "")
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
