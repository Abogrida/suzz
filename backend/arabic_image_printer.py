# -*- coding: utf-8 -*-
"""
Arabic Text to Image Converter for Thermal Printers
الحل النهائي: تحويل النص العربي إلى صورة
"""
from PIL import Image, ImageDraw, ImageFont
import os

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    ARABIC_SUPPORT = True
except:
    ARABIC_SUPPORT = False


def text_to_image(text: str, font_size: int = 24, width: int = 384) -> Image.Image:
    """
    تحويل النص العربي إلى صورة
    
    Args:
        text: النص المراد تحويله
        font_size: حجم الخط
        width: عرض الصورة (384 pixels = 58mm thermal printer)
    
    Returns:
        Image: صورة تحتوي على النص
    """
    # معالجة النص العربي
    if ARABIC_SUPPORT:
        try:
            reshaped_text = arabic_reshaper.reshape(text)
            bidi_text = get_display(reshaped_text)
        except:
            bidi_text = text
    else:
        bidi_text = text
    
    # محاولة تحميل خط عربي
    font = None
    arabic_fonts = [
        'C:\\Windows\\Fonts\\arial.ttf',
        'C:\\Windows\\Fonts\\tahoma.ttf',
        'C:\\Windows\\Fonts\\calibri.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/System/Library/Fonts/Helvetica.ttc',
    ]
    
    for font_path in arabic_fonts:
        if os.path.exists(font_path):
            try:
                font = ImageFont.truetype(font_path, font_size)
                break
            except:
                continue
    
    if font is None:
        # استخدام الخط الافتراضي
        font = ImageFont.load_default()
    
    # إنشاء صورة مؤقتة لحساب حجم النص
    temp_img = Image.new('RGB', (width, 100), color='white')
    temp_draw = ImageDraw.Draw(temp_img)
    
    # حساب حجم النص
    bbox = temp_draw.textbbox((0, 0), bidi_text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    
    # إنشاء الصورة النهائية
    height = max(text_height + 10, 30)
    img = Image.new('RGB', (width, height), color='white')
    draw = ImageDraw.Draw(img)
    
    # رسم النص (محاذاة لليمين للعربي)
    x = width - text_width - 5  # من اليمين
    y = 5
    draw.text((x, y), bidi_text, font=font, fill='black')
    
    # تحويل إلى 1-bit (أبيض وأسود)
    img = img.convert('1')
    
    return img


def print_arabic_as_image(text: str, printer_name: str) -> bytes:
    """
    طباعة النص العربي كصورة باستخدام ESC * command
    
    Args:
        text: النص المراد طباعته
        printer_name: اسم الطابعة
    
    Returns:
        bytes: بيانات ESC/POS للطباعة
    """
    # تحويل النص إلى صورة
    img = text_to_image(text)
    
    # تحويل الصورة إلى ESC/POS bitmap
    width = img.width
    height = img.height
    
    # ESC/POS commands
    ESC = b'\x1B'
    
    # ESC * m nL nH d1...dk
    # m = mode (33 = 24-dot double-density)
    # nL, nH = width in bytes
    
    pixels = list(img.getdata())
    bytes_per_line = (width + 7) // 8
    
    bitmap_data = b''
    
    # Process image in 24-pixel high strips
    for y in range(0, height, 24):
        strip_height = min(24, height - y)
        
        # ESC * command for this strip
        nL = bytes_per_line & 0xFF
        nH = (bytes_per_line >> 8) & 0xFF
        
        strip_data = bytearray()
        
        # For each column
        for x in range(width):
            # Collect 24 vertical pixels (3 bytes)
            for byte_num in range(3):  # 3 bytes = 24 pixels
                byte_value = 0
                for bit in range(8):
                    pixel_y = y + byte_num * 8 + bit
                    if pixel_y < height:
                        pixel_index = pixel_y * width + x
                        if pixel_index < len(pixels) and pixels[pixel_index] == 0:  # Black
                            byte_value |= (1 << (7 - bit))
                strip_data.append(byte_value)
        
        # Add ESC * command + data for this strip
        bitmap_data += ESC + b'*' + bytes([33, nL, nH]) + strip_data + b'\n'
    
    return bitmap_data
