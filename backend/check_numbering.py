"""
Script to check current numbering status
"""
import sqlite3
import os

# Database file path
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cashier.db")

def check_numbering():
    """Check current numbering status"""
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    cursor = conn.cursor()
    
    try:
        # Check orders
        cursor.execute("SELECT COUNT(*) FROM orders")
        orders_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT MIN(order_number), MAX(order_number) FROM orders")
        order_min_max = cursor.fetchone()
        order_min = order_min_max[0] if order_min_max[0] else 0
        order_max = order_min_max[1] if order_min_max[1] else 0
        
        # Check invoices
        cursor.execute("SELECT COUNT(*) FROM invoices")
        invoices_count = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT 
                MIN(CASE 
                    WHEN invoice_number GLOB '[0-9]*' THEN CAST(invoice_number AS INTEGER)
                    WHEN invoice_number LIKE 'INV%' THEN CAST(SUBSTR(invoice_number, 4) AS INTEGER)
                    ELSE NULL
                END),
                MAX(CASE 
                    WHEN invoice_number GLOB '[0-9]*' THEN CAST(invoice_number AS INTEGER)
                    WHEN invoice_number LIKE 'INV%' THEN CAST(SUBSTR(invoice_number, 4) AS INTEGER)
                    ELSE NULL
                END)
            FROM invoices
        """)
        invoice_min_max = cursor.fetchone()
        invoice_min = invoice_min_max[0] if invoice_min_max[0] else 0
        invoice_max = invoice_min_max[1] if invoice_min_max[1] else 0
        
        # Get sample invoice numbers
        cursor.execute("SELECT invoice_number FROM invoices ORDER BY id DESC LIMIT 5")
        sample_invoices = [row[0] for row in cursor.fetchall()]
        
        print("=" * 60)
        print("📊 Current Numbering Status")
        print("=" * 60)
        print(f"\n📦 Orders:")
        print(f"   - Total Count: {orders_count}")
        print(f"   - Min Order Number: {order_min}")
        print(f"   - Max Order Number: {order_max}")
        print(f"   - Next Order Number: {order_max + 1 if order_max > 0 else 1}")
        
        print(f"\n🧾 Invoices:")
        print(f"   - Total Count: {invoices_count}")
        print(f"   - Min Invoice Number: {invoice_min}")
        print(f"   - Max Invoice Number: {invoice_max}")
        print(f"   - Next Invoice Number: {invoice_max + 1 if invoice_max > 0 else 1}")
        
        if sample_invoices:
            print(f"\n   - Sample Invoice Numbers (last 5):")
            for inv in sample_invoices:
                print(f"     • {inv}")
        
        print("\n" + "=" * 60)
        
        if order_max > 1000 or invoice_max > 1000:
            print("\n⚠️  WARNING: Numbers are very high!")
            print("   Consider running reset_orders.py to start from 1")
        elif order_max == 0 and invoice_max == 0:
            print("\n✅ System is ready! Next numbers will be 1")
        else:
            print(f"\n✅ Current numbering: Orders start at {order_min}, Invoices start at {invoice_min}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        conn.close()

if __name__ == "__main__":
    check_numbering()















