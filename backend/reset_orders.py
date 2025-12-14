"""
Script to reset all orders and invoices, and reset numbering to start from 1
"""
import sqlite3
import os

# Database file path
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cashier.db")

def reset_orders_and_invoices():
    """Delete all orders, invoices, and reset numbering"""
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    cursor = conn.cursor()
    
    try:
        # Delete all order items first (foreign key constraint)
        cursor.execute("DELETE FROM order_items")
        print("Deleted all order items")
        
        # Delete all orders
        cursor.execute("DELETE FROM orders")
        print("Deleted all orders")
        
        # Delete all invoices
        cursor.execute("DELETE FROM invoices")
        print("Deleted all invoices")
        
        # Delete all tables (if table exists)
        try:
            cursor.execute("DELETE FROM tables")
            print("Deleted all tables")
        except sqlite3.OperationalError:
            print("Tables table does not exist, skipping")
        
        # Reset SQLite sequence counters
        try:
            cursor.execute("DELETE FROM sqlite_sequence WHERE name IN ('orders', 'invoices', 'order_items', 'tables')")
            print("Reset sequence counters")
        except sqlite3.OperationalError:
            print("No sequence counters to reset")
        
        # Verify reset
        cursor.execute("SELECT COUNT(*) FROM orders")
        orders_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM invoices")
        invoices_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM order_items")
        items_count = cursor.fetchone()[0]
        
        print(f"\n[SUCCESS] Verification:")
        print(f"   - Orders: {orders_count}")
        print(f"   - Invoices: {invoices_count}")
        print(f"   - Order Items: {items_count}")
        print(f"\n[INFO] Next order number will be: 1")
        print(f"[INFO] Next invoice number will be: 1")
        
        conn.commit()
        print("\n[SUCCESS] Successfully reset all orders, invoices, and tables!")
        print("[INFO] Numbering will now start from 1 for new orders and invoices")
        
    except Exception as e:
        conn.rollback()
        print(f"[ERROR] Error: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    print("[WARNING] This will delete ALL orders, invoices, and tables!")
    response = input("Are you sure you want to continue? (yes/no): ")
    if response.lower() in ["yes", "y"]:
        reset_orders_and_invoices()
    else:
        print("Operation cancelled.")

