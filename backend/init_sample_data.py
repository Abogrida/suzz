"""
Initialize sample data for testing
Run this once to populate the database with sample products
"""
from db import init_db, get_db

def init_sample_data():
    db = get_db()
    cursor = db.cursor()
    
    # Check if products already exist
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] > 0:
        print("Sample data already exists. Skipping...")
        db.close()
        return
    
    # Get category IDs
    cursor.execute("SELECT id, name FROM categories")
    categories = {row["name"]: row["id"] for row in cursor.fetchall()}
    
    # Sample products
    sample_products = [
        # Drinks
        ("میکس سوزز", 135, categories.get("drinks", 1)),
        ("موخيتو توت ازرق", 100, categories.get("drinks", 1)),
        ("موخيتو", 80, categories.get("drinks", 1)),
        ("بلو هواي", 95, categories.get("drinks", 1)),
        ("صن رايز", 75, categories.get("drinks", 1)),
        ("صن شاين", 75, categories.get("drinks", 1)),
        ("بيبسي", 30, categories.get("drinks", 1)),
        ("شيري كولا", 95, categories.get("drinks", 1)),
        ("بلو سكاي", 95, categories.get("drinks", 1)),
        ("قهوه ترکي S", 30, categories.get("drinks", 1)),
        ("مياه M", 10, categories.get("drinks", 1)),
        ("شاي الافطار S", 25, categories.get("drinks", 1)),
        ("بيبسي L", 30, categories.get("drinks", 1)),
        ("فيروز L", 30, categories.get("drinks", 1)),
        
        # Breakfast
        ("بيض مقلي", 25, categories.get("breakfast", 2)),
        ("فول", 20, categories.get("breakfast", 2)),
        ("جبنة", 30, categories.get("breakfast", 2)),
        
        # Lunch
        ("كبسة", 50, categories.get("lunch", 3)),
        ("منسف", 60, categories.get("lunch", 3)),
        ("شاورما", 45, categories.get("lunch", 3)),
        
        # Desserts
        ("كنافة", 35, categories.get("desserts", 4)),
        ("بقلاوة", 30, categories.get("desserts", 4)),
        ("حلاوة", 25, categories.get("desserts", 4)),
    ]
    
    cursor.executemany("""
        INSERT INTO products (name, price, category_id, enabled)
        VALUES (?, ?, ?, 1)
    """, sample_products)
    
    db.commit()
    db.close()
    print(f"Added {len(sample_products)} sample products!")

if __name__ == "__main__":
    init_db()
    init_sample_data()

