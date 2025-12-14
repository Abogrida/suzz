import os
import sys
import psycopg2
from dotenv import load_dotenv

# Add the parent directory to sys.path to allow importing from backend
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.db import get_db_connection

def init_cloud_db():
    print("Connecting to Supabase Cloud DB...")
    conn = get_db_connection(use_cloud=True)
    
    if not conn:
        print("Failed to connect to Cloud DB. Check your .env file.")
        return

    print("Connection successful! Creating tables...")
    cursor = conn.cursor()

    try:
        # 1. Categories
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                is_enabled BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. Products
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                price DOUBLE PRECISION NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                image_path TEXT,
                is_enabled BOOLEAN DEFAULT TRUE,
                price_s DOUBLE PRECISION,
                price_m DOUBLE PRECISION,
                price_l DOUBLE PRECISION,
                has_sizes BOOLEAN DEFAULT FALSE,
                is_hidden_on_tablet BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 3. Orders
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                order_number INTEGER NOT NULL,
                table_number INTEGER DEFAULT 0,
                customer_name TEXT,
                customer_phone TEXT,
                notes TEXT,
                status TEXT DEFAULT 'pending',
                total_amount DOUBLE PRECISION NOT NULL,
                invoice_number TEXT,
                branch TEXT DEFAULT 'الفرع الرئيسي',
                cashier TEXT DEFAULT 'كاشير',
                discount_amount DOUBLE PRECISION DEFAULT 0,
                tax_amount DOUBLE PRECISION DEFAULT 0,
                vat_amount DOUBLE PRECISION DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                shift_id INTEGER,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 4. Order Items
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                product_id INTEGER REFERENCES products(id),
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price DOUBLE PRECISION NOT NULL,
                total DOUBLE PRECISION NOT NULL,
                size TEXT,
                additions TEXT,
                notes TEXT,
                is_printed BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 5. Invoices
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id SERIAL PRIMARY KEY,
                invoice_number TEXT NOT NULL UNIQUE,
                order_id INTEGER NOT NULL REFERENCES orders(id),
                order_number TEXT NOT NULL,
                table_number INTEGER DEFAULT 0,
                customer_name TEXT,
                customer_phone TEXT,
                invoice_location TEXT DEFAULT 'سفری',
                total_amount DOUBLE PRECISION NOT NULL,
                quantity INTEGER DEFAULT 1,
                discount_amount DOUBLE PRECISION DEFAULT 0,
                tax_amount DOUBLE PRECISION DEFAULT 0,
                total_before_vat DOUBLE PRECISION NOT NULL DEFAULT 0,
                vat_amount DOUBLE PRECISION DEFAULT 0,
                net_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                status TEXT DEFAULT 'paid',
                payment_method TEXT DEFAULT 'cash',
                branch TEXT DEFAULT 'الفرع الرئيسي',
                cashier TEXT DEFAULT 'كاشير',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                shift_id INTEGER,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 6. Tables (Restaurant Tables)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tables (
                id SERIAL PRIMARY KEY,
                table_number INTEGER NOT NULL UNIQUE,
                customer_name TEXT,
                phone TEXT,
                status TEXT DEFAULT 'open',
                order_id INTEGER REFERENCES orders(id),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                playstation_start_time TIMESTAMP,
                playstation_type TEXT
            );
        """)

        # 7. Shifts
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS shifts (
                id SERIAL PRIMARY KEY,
                shift_name TEXT NOT NULL,
                shift_number INTEGER DEFAULT 1,
                shift_date DATE NOT NULL,
                opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP,
                opened_by TEXT,
                closed_by TEXT,
                status TEXT DEFAULT 'open',
                total_revenue DOUBLE PRECISION DEFAULT 0,
                total_orders INTEGER DEFAULT 0,
                total_invoices INTEGER DEFAULT 0,
                cash_drawer_amount DOUBLE PRECISION DEFAULT 0,
                cash_expected DOUBLE PRECISION DEFAULT 0,
                cash_difference DOUBLE PRECISION DEFAULT 0,
                notes TEXT,
                uuid TEXT,
                sync_status TEXT DEFAULT 'synced',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(shift_name, shift_date, shift_number)
            );
        """)
        
        # 8. Settings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id SERIAL PRIMARY KEY,
                key TEXT NOT NULL UNIQUE,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Product Additions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS product_additions (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        conn.commit()
        print("All tables created successfully on Supabase!")
        
    except Exception as e:
        print(f"Error creating tables: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    init_cloud_db()
