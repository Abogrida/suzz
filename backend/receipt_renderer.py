import os
import sys
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
from datetime import datetime

class ReceiptRenderer:
    def __init__(self, width_mm=80, dpi=203):
        self.width_mm = width_mm
        self.dpi = dpi
        # Calculate width in pixels (80mm is approx 576 dots at 203dpi, but usually 550-570 is safe)
        self.width_px = int((width_mm / 25.4) * dpi)
        self.font_path = "arial.ttf" # Standard Windows font
        self.bold_font_path = "arialbd.ttf"
        
        # Define font sizes
        self.font_size_small = 20
        self.font_size_normal = 24
        self.font_size_large = 30
        self.font_size_xlarge = 40
        
        # Load fonts
        try:
            self.font_small = ImageFont.truetype(self.font_path, self.font_size_small)
            self.font_normal = ImageFont.truetype(self.font_path, self.font_size_normal)
            self.font_large = ImageFont.truetype(self.bold_font_path, self.font_size_large)
            self.font_xlarge = ImageFont.truetype(self.bold_font_path, self.font_size_xlarge)
        except IOError:
            # Fallback if fonts not found (e.g. on Linux)
            self.font_small = ImageFont.load_default()
            self.font_normal = ImageFont.load_default()
            self.font_large = ImageFont.load_default()
            self.font_xlarge = ImageFont.load_default()

    def _reshape_text(self, text):
        if not text:
            return ""
        reshaped_text = arabic_reshaper.reshape(str(text))
        bidi_text = get_display(reshaped_text)
        return bidi_text

    def _draw_text_centered(self, draw, text, font, y, width):
        text = self._reshape_text(text)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        x = (width - text_width) / 2
        draw.text((x, y), text, font=font, fill=0)
        return bbox[3] - bbox[1] + 10 # Return height + padding

    def _draw_text_left(self, draw, text, font, y):
        text = self._reshape_text(text)
        draw.text((10, y), text, font=font, fill=0)
        bbox = draw.textbbox((0, 0), text, font=font)
        return bbox[3] - bbox[1] + 10

    def _draw_text_right(self, draw, text, font, y, width):
        text = self._reshape_text(text)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        x = width - text_width - 10
        draw.text((x, y), text, font=font, fill=0)
        return bbox[3] - bbox[1] + 10

    def generate_kitchen_receipt(self, order):
        # Create a dummy image to calculate height
        dummy_img = Image.new('1', (self.width_px, 10000), 255)
        draw = ImageDraw.Draw(dummy_img)
        
        y = 20
        
        # Header
        y += self._draw_text_centered(draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(draw, "إيصال مطبخ", self.font_large, y, self.width_px)
        y += 20
        
        # Order Info
        y += self._draw_text_centered(draw, f"رقم الطلب: {order.order_number}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(draw, f"الطاولة: {order.table_number}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(draw, order.created_at, self.font_small, y, self.width_px)
        y += 20
        
        # Separator
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        
        # Items
        for item in order.items:
            # Quantity and Name
            item_text = f"{item.quantity}x {item.product_name}"
            if item.size:
                item_text += f" ({item.size})"
            
            y += self._draw_text_centered(draw, item_text, self.font_large, y, self.width_px)
            
            # Additions
            if item.additions:
                additions_text = f"({item.additions})"
                y += self._draw_text_centered(draw, additions_text, self.font_normal, y, self.width_px)
            
            # Notes
            if item.notes:
                notes_text = f"ملاحظات: {item.notes}"
                y += self._draw_text_centered(draw, notes_text, self.font_normal, y, self.width_px)
            
            y += 10 # Spacing between items
            
        # Separator
        y += 10
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        
        # Footer
        y += self._draw_text_centered(draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        y += 20
        
        # Create final image
        final_img = Image.new('1', (self.width_px, y), 255)
        final_draw = ImageDraw.Draw(final_img)
        
        # Redraw everything on final image
        y = 20
        y += self._draw_text_centered(final_draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(final_draw, "إيصال مطبخ", self.font_large, y, self.width_px)
        y += 20
        y += self._draw_text_centered(final_draw, f"رقم الطلب: {order.order_number}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"الطاولة: {order.table_number}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(final_draw, order.created_at, self.font_small, y, self.width_px)
        y += 20
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        for item in order.items:
            item_text = f"{item.quantity}x {item.product_name}"
            if item.size:
                item_text += f" ({item.size})"
            y += self._draw_text_centered(final_draw, item_text, self.font_large, y, self.width_px)
            if item.additions:
                additions_text = f"({item.additions})"
                y += self._draw_text_centered(final_draw, additions_text, self.font_normal, y, self.width_px)
            if item.notes:
                notes_text = f"ملاحظات: {item.notes}"
                y += self._draw_text_centered(final_draw, notes_text, self.font_normal, y, self.width_px)
            y += 10
        y += 10
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        y += self._draw_text_centered(final_draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        
        return final_img

    def generate_customer_invoice(self, order, invoice):
        # Create a dummy image to calculate height
        dummy_img = Image.new('1', (self.width_px, 10000), 255)
        draw = ImageDraw.Draw(dummy_img)
        
        y = 20
        
        # Logo (if exists) - Placeholder for now, or text
        y += self._draw_text_centered(draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(draw, "فاتورة عميل", self.font_large, y, self.width_px)
        y += 20
        
        # Info
        y += self._draw_text_centered(draw, f"فاتورة #: {invoice.invoice_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"طلب #: {order.order_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"التاريخ: {invoice.created_at}", self.font_small, y, self.width_px)
        y += self._draw_text_centered(draw, f"الكاشير: {invoice.cashier}", self.font_small, y, self.width_px)
        y += self._draw_text_centered(draw, f"النوع: {invoice.invoice_location}", self.font_small, y, self.width_px)
        y += 20
        
        # Separator
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 5
        
        # Table Header
        # Draw manually to handle columns
        header_y = y
        col1_x = self.width_px - 10 # Right aligned (Item)
        col2_x = 100 # Left aligned (Price)
        col3_x = 10 # Left aligned (Qty)
        
        # We need to calculate x positions for RTL text
        # Simple approach: Item (Right), Price (Left), Qty (Far Left)
        
        # Headers
        draw.text((self.width_px - 80, y), self._reshape_text("الصنف"), font=self.font_normal, fill=0)
        draw.text((100, y), self._reshape_text("السعر"), font=self.font_normal, fill=0)
        draw.text((10, y), self._reshape_text("العدد"), font=self.font_normal, fill=0)
        y += 30
        draw.line((10, y, self.width_px - 10, y), fill=0, width=1)
        y += 10
        
        # Items
        for item in invoice.items:
            # Item Name (Right)
            name_text = item.product_name
            if item.size:
                name_text += f" ({item.size})"
            
            # Handle long names by wrapping or just letting it flow?
            # For simplicity, let's just draw it.
            # Right align name
            name_reshaped = self._reshape_text(name_text)
            bbox = draw.textbbox((0, 0), name_reshaped, font=self.font_normal)
            name_w = bbox[2] - bbox[0]
            draw.text((self.width_px - 10 - name_w, y), name_reshaped, font=self.font_normal, fill=0)
            
            # Price (Leftish)
            price_text = f"{item.price:.2f}"
            draw.text((100, y), price_text, font=self.font_normal, fill=0)
            
            # Qty (Left)
            qty_text = str(item.quantity)
            draw.text((20, y), qty_text, font=self.font_normal, fill=0)
            
            y += 30
            
            # Additions
            if item.additions:
                add_text = f"(+ {item.additions})"
                add_reshaped = self._reshape_text(add_text)
                bbox = draw.textbbox((0, 0), add_reshaped, font=self.font_small)
                add_w = bbox[2] - bbox[0]
                draw.text((self.width_px - 20 - add_w, y), add_reshaped, font=self.font_small, fill=0)
                y += 25

        y += 10
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        
        # Totals
        # Total
        total_text = f"الإجمالي: {invoice.total_amount:.2f}"
        y += self._draw_text_centered(draw, total_text, self.font_large, y, self.width_px)
        
        if invoice.discount_amount > 0:
            disc_text = f"الخصم: {invoice.discount_amount:.2f}"
            y += self._draw_text_centered(draw, disc_text, self.font_normal, y, self.width_px)
            
        if invoice.tax_amount > 0:
            tax_text = f"الضريبة: {invoice.tax_amount:.2f}"
            y += self._draw_text_centered(draw, tax_text, self.font_normal, y, self.width_px)
            
        # Net
        net_text = f"المطلوب: {invoice.net_amount:.2f}"
        y += self._draw_text_centered(draw, net_text, self.font_xlarge, y, self.width_px)
        
        y += 20
        y += self._draw_text_centered(draw, "شكرا لزيارتكم", self.font_normal, y, self.width_px)
        y += 10
        y += self._draw_text_centered(draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        y += 20
        
        # Final render
        final_img = Image.new('1', (self.width_px, y), 255)
        final_draw = ImageDraw.Draw(final_img)
        
        # Copy-paste logic (simplified for brevity, ideally refactor to avoid duplication)
        # Re-running the drawing logic on final_img
        y = 20
        y += self._draw_text_centered(final_draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(final_draw, "فاتورة عميل", self.font_large, y, self.width_px)
        y += 20
        y += self._draw_text_centered(final_draw, f"فاتورة #: {invoice.invoice_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"طلب #: {order.order_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"التاريخ: {invoice.created_at}", self.font_small, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"الكاشير: {invoice.cashier}", self.font_small, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"النوع: {invoice.invoice_location}", self.font_small, y, self.width_px)
        y += 20
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 5
        final_draw.text((self.width_px - 80, y), self._reshape_text("الصنف"), font=self.font_normal, fill=0)
        final_draw.text((100, y), self._reshape_text("السعر"), font=self.font_normal, fill=0)
        final_draw.text((10, y), self._reshape_text("العدد"), font=self.font_normal, fill=0)
        y += 30
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=1)
        y += 10
        for item in invoice.items:
            name_text = item.product_name
            if item.size:
                name_text += f" ({item.size})"
            name_reshaped = self._reshape_text(name_text)
            bbox = final_draw.textbbox((0, 0), name_reshaped, font=self.font_normal)
            name_w = bbox[2] - bbox[0]
            final_draw.text((self.width_px - 10 - name_w, y), name_reshaped, font=self.font_normal, fill=0)
            price_text = f"{item.price:.2f}"
            final_draw.text((100, y), price_text, font=self.font_normal, fill=0)
            qty_text = str(item.quantity)
            final_draw.text((20, y), qty_text, font=self.font_normal, fill=0)
            y += 30
            if item.additions:
                add_text = f"(+ {item.additions})"
                add_reshaped = self._reshape_text(add_text)
                bbox = final_draw.textbbox((0, 0), add_reshaped, font=self.font_small)
                add_w = bbox[2] - bbox[0]
                final_draw.text((self.width_px - 20 - add_w, y), add_reshaped, font=self.font_small, fill=0)
                y += 25
        y += 10
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        total_text = f"الإجمالي: {invoice.total_amount:.2f}"
        y += self._draw_text_centered(final_draw, total_text, self.font_large, y, self.width_px)
        if invoice.discount_amount > 0:
            disc_text = f"الخصم: {invoice.discount_amount:.2f}"
            y += self._draw_text_centered(final_draw, disc_text, self.font_normal, y, self.width_px)
        if invoice.tax_amount > 0:
            tax_text = f"الضريبة: {invoice.tax_amount:.2f}"
            y += self._draw_text_centered(final_draw, tax_text, self.font_normal, y, self.width_px)
        net_text = f"المطلوب: {invoice.net_amount:.2f}"
        y += self._draw_text_centered(final_draw, net_text, self.font_xlarge, y, self.width_px)
        y += 20
        y += self._draw_text_centered(final_draw, "شكرا لزيارتكم", self.font_normal, y, self.width_px)
        y += 10
        y += self._draw_text_centered(final_draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        
        return final_img

    def generate_shift_report(self, shift, orders, invoices, total_cash, total_card):
        # Create a dummy image to calculate height
        dummy_img = Image.new('1', (self.width_px, 10000), 255)
        draw = ImageDraw.Draw(dummy_img)
        
        y = 20
        y += self._draw_text_centered(draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(draw, "تقرير شيفت", self.font_large, y, self.width_px)
        y += 20
        
        y += self._draw_text_centered(draw, f"الشيفت: {shift.shift_name}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(draw, f"رقم: {shift.shift_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"التاريخ: {shift.shift_date}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"فتح: {shift.opened_at}", self.font_small, y, self.width_px)
        if shift.closed_at:
            y += self._draw_text_centered(draw, f"إغلاق: {shift.closed_at}", self.font_small, y, self.width_px)
        y += 20
        
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        
        # Financials
        y += self._draw_text_centered(draw, "الملخص المالي", self.font_large, y, self.width_px)
        y += 10
        
        y += self._draw_text_centered(draw, f"إجمالي المبيعات: {shift.total_revenue:.2f}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(draw, f"عدد الطلبات: {shift.total_orders}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"عدد الفواتير: {shift.total_invoices}", self.font_normal, y, self.width_px)
        y += 10
        
        y += self._draw_text_centered(draw, f"نقدي: {total_cash:.2f}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"بطاقة: {total_card:.2f}", self.font_normal, y, self.width_px)
        y += 20
        
        draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        
        # Cash Reconciliation
        y += self._draw_text_centered(draw, "مطابقة النقدية", self.font_large, y, self.width_px)
        y += 10
        y += self._draw_text_centered(draw, f"المتوقع: {shift.cash_expected:.2f}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(draw, f"الفعلي: {shift.cash_drawer_amount:.2f}", self.font_normal, y, self.width_px)
        
        diff = shift.cash_difference
        diff_text = f"الفرق: {diff:.2f}"
        y += self._draw_text_centered(draw, diff_text, self.font_large, y, self.width_px)
        
        y += 20
        y += self._draw_text_centered(draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        y += 20
        
        # Final render
        final_img = Image.new('1', (self.width_px, y), 255)
        final_draw = ImageDraw.Draw(final_img)
        
        y = 20
        y += self._draw_text_centered(final_draw, "دوار العمده", self.font_xlarge, y, self.width_px)
        y += self._draw_text_centered(final_draw, "تقرير شيفت", self.font_large, y, self.width_px)
        y += 20
        y += self._draw_text_centered(final_draw, f"الشيفت: {shift.shift_name}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"رقم: {shift.shift_number}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"التاريخ: {shift.shift_date}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"فتح: {shift.opened_at}", self.font_small, y, self.width_px)
        if shift.closed_at:
            y += self._draw_text_centered(final_draw, f"إغلاق: {shift.closed_at}", self.font_small, y, self.width_px)
        y += 20
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        y += self._draw_text_centered(final_draw, "الملخص المالي", self.font_large, y, self.width_px)
        y += 10
        y += self._draw_text_centered(final_draw, f"إجمالي المبيعات: {shift.total_revenue:.2f}", self.font_large, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"عدد الطلبات: {shift.total_orders}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"عدد الفواتير: {shift.total_invoices}", self.font_normal, y, self.width_px)
        y += 10
        y += self._draw_text_centered(final_draw, f"نقدي: {total_cash:.2f}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"بطاقة: {total_card:.2f}", self.font_normal, y, self.width_px)
        y += 20
        final_draw.line((10, y, self.width_px - 10, y), fill=0, width=2)
        y += 10
        y += self._draw_text_centered(final_draw, "مطابقة النقدية", self.font_large, y, self.width_px)
        y += 10
        y += self._draw_text_centered(final_draw, f"المتوقع: {shift.cash_expected:.2f}", self.font_normal, y, self.width_px)
        y += self._draw_text_centered(final_draw, f"الفعلي: {shift.cash_drawer_amount:.2f}", self.font_normal, y, self.width_px)
        diff = shift.cash_difference
        diff_text = f"الفرق: {diff:.2f}"
        y += self._draw_text_centered(final_draw, diff_text, self.font_large, y, self.width_px)
        y += 20
        y += self._draw_text_centered(final_draw, "Powered by Abogrida.com", self.font_small, y, self.width_px)
        
        return final_img
