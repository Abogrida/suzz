"""
Initialize menu data with the complete coffee shop menu
This will be run automatically when building the EXE
"""
from db import init_db, get_db

def init_menu_data():
    """Initialize the complete menu with categories and products"""
    db = get_db()
    cursor = db.cursor()
    
    # Check if categories already exist
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] > 0:
        print("Menu data already exists. Skipping...")
        db.close()
        return
    
    # Create categories
    categories_data = [
        ("Coffee", "قهوة"),
        ("Tea", "شاي"),
        ("Hot Beverages", "مشروبات ساخنة"),
        ("Cold Beverages", "مشروبات باردة"),
        ("Frappe", "فرابيه"),
        ("Cold Coffee", "قهوة باردة"),
        ("Additions", "إضافات"),
    ]
    
    category_ids = {}
    for cat_en, cat_ar in categories_data:
        cursor.execute("INSERT INTO categories (name) VALUES (?)", (cat_ar,))
        category_id = cursor.lastrowid
        category_ids[cat_en] = category_id
        print(f"[SUCCESS] Created category: {cat_ar} (ID: {category_id})")
    
    # Coffee products
    coffee_products = [
        ("Cappuccino", "كابتشينو", 0, category_ids["Coffee"]),
        ("Latte", "لاتيه", 0, category_ids["Coffee"]),
        ("Lotus latte", "لاتيه لوتس", 0, category_ids["Coffee"]),
        ("Mocha", "موكا", 0, category_ids["Coffee"]),
        ("White mocca", "موكا وايت", 0, category_ids["Coffee"]),
        ("Cortado", "كورتادو", 0, category_ids["Coffee"]),
        ("Flat white", "فلات وايت", 0, category_ids["Coffee"]),
        ("Spanish latte", "لاتيه إسباني", 0, category_ids["Coffee"]),
        ("Pistachio latte", "لاتيه فستق", 0, category_ids["Coffee"]),
        ("Caramel macciato", "كراميل ماكياتو", 0, category_ids["Coffee"]),
        ("Double chocolate mocca", "موكا شوكولاتة مزدوجة", 0, category_ids["Coffee"]),
        ("American coffe", "قهوة أمريكية", 0, category_ids["Coffee"]),
        ("Turkish coffe", "قهوة تركية", 0, category_ids["Coffee"]),
        ("Nutella coffe", "قهوة نوتيلا", 0, category_ids["Coffee"]),
        ("Espresso", "إسبريسو", 0, category_ids["Coffee"]),
        ("Espresso conpana", "إسبريسو كونبانا", 0, category_ids["Coffee"]),
        ("Machiato", "ماكياتو", 0, category_ids["Coffee"]),
        ("French coffe", "قهوة فرنسية", 0, category_ids["Coffee"]),
        ("flavored coffe", "قهوة بنكهة", 0, category_ids["Coffee"]),
    ]
    
    # Tea products
    tea_products = [
        ("Tea", "شاي", 0, category_ids["Tea"]),
        ("Karak tea", "شاي كرك", 0, category_ids["Tea"]),
        ("Flavor tea", "شاي بنكهة", 0, category_ids["Tea"]),
        ("Milk tea", "شاي بالحليب", 0, category_ids["Tea"]),
        ("Mint", "نعناع", 0, category_ids["Tea"]),
        ("Anis", "يانسون", 0, category_ids["Tea"]),
    ]
    
    # Hot Beverages
    hot_beverages = [
        ("Hot chocolate (oreo)", "شوكولاتة ساخنة (أوريو)", 0, category_ids["Hot Beverages"]),
        ("Hot chocolate (Marshmello)", "شوكولاتة ساخنة (مارشميلو)", 0, category_ids["Hot Beverages"]),
        ("Hot cidear", "سايدر ساخن", 0, category_ids["Hot Beverages"]),
        ("Flu cocktail", "كوكتيل فلو", 0, category_ids["Hot Beverages"]),
    ]
    
    # Cold Beverages
    cold_beverages = [
        ("Smoothie (Ask)", "سموذي (اسأل)", 0, category_ids["Cold Beverages"]),
        ("Milk shake (Ask)", "ميلك شيك (اسأل)", 0, category_ids["Cold Beverages"]),
        ("Milk shake (pistachio)", "ميلك شيك (فستق)", 0, category_ids["Cold Beverages"]),
        ("Milk shake (lotus)", "ميلك شيك (لوتس)", 0, category_ids["Cold Beverages"]),
        ("Milk shake (nutella)", "ميلك شيك (نوتيلا)", 0, category_ids["Cold Beverages"]),
        ("Milk shake (peanut butter)", "ميلك شيك (زبدة فول سوداني)", 0, category_ids["Cold Beverages"]),
        ("Fresh juice", "عصير طازج", 0, category_ids["Cold Beverages"]),
        ("Soda up (Ask flavor)", "سودا أب (اسأل عن النكهة)", 0, category_ids["Cold Beverages"]),
        ("Summer drink (ask flavor)", "مشروب صيفي (اسأل عن النكهة)", 0, category_ids["Cold Beverages"]),
        ("Cherry cola", "كولا كرز", 0, category_ids["Cold Beverages"]),
        ("moheto", "موهيتو", 0, category_ids["Cold Beverages"]),
        ("Yougart (Ask)", "زبادي (اسأل)", 0, category_ids["Cold Beverages"]),
        ("Penacolada", "بينا كولادا", 0, category_ids["Cold Beverages"]),
    ]
    
    # Frappe products
    frappe_products = [
        ("Latte frappe", "لاتيه فرابيه", 0, category_ids["Frappe"]),
        ("Double espresso frappe", "إسبريسو مزدوج فرابيه", 0, category_ids["Frappe"]),
        ("Mocha frappe", "موكا فرابيه", 0, category_ids["Frappe"]),
        ("White mocha frappe", "موكا وايت فرابيه", 0, category_ids["Frappe"]),
        ("Caramel macchiato frappe", "كراميل ماكياتو فرابيه", 0, category_ids["Frappe"]),
        ("Lotus latte frappe", "لاتيه لوتس فرابيه", 0, category_ids["Frappe"]),
        ("No-espresso frappe", "فرابيه بدون إسبريسو", 0, category_ids["Frappe"]),
        ("White chocolate frappe", "شوكولاتة بيضاء فرابيه", 0, category_ids["Frappe"]),
        ("Oreo frappe", "أوريو فرابيه", 0, category_ids["Frappe"]),
        ("Caramel frappe", "كراميل فرابيه", 0, category_ids["Frappe"]),
        ("Nutella frappe", "نوتيلا فرابيه", 0, category_ids["Frappe"]),
    ]
    
    # Cold Coffee products
    cold_coffee_products = [
        ("Ice latte", "لاتيه مثلج", 0, category_ids["Cold Coffee"]),
        ("Ice Spanish latte", "لاتيه إسباني مثلج", 0, category_ids["Cold Coffee"]),
        ("Lotus latte", "لاتيه لوتس", 0, category_ids["Cold Coffee"]),
        ("Ice Americano", "أمريكية مثلجة", 0, category_ids["Cold Coffee"]),
        ("Ice mocha", "موكا مثلجة", 0, category_ids["Cold Coffee"]),
        ("Ice white mocha", "موكا وايت مثلجة", 0, category_ids["Cold Coffee"]),
        ("Ice caramel macchiato", "كراميل ماكياتو مثلج", 0, category_ids["Cold Coffee"]),
    ]
    
    # Additions (these are already in product_additions table, but we can add them as products too if needed)
    # Actually, additions should stay in product_additions table only
    
    # Insert all products
    all_products = coffee_products + tea_products + hot_beverages + cold_beverages + frappe_products + cold_coffee_products
    
    # Convert to format: (name, price, category_id, is_enabled, has_sizes)
    products_to_insert = [(name_ar, price, cat_id, 1, 0) for name_en, name_ar, price, cat_id in all_products]
    
    cursor.executemany("""
        INSERT INTO products (name, price, category_id, is_enabled, has_sizes)
        VALUES (?, ?, ?, ?, ?)
    """, products_to_insert)
    
    db.commit()
    print(f"[SUCCESS] Added {len(all_products)} products to the menu!")
    
    # Ensure default additions exist
    cursor.execute("SELECT COUNT(*) FROM product_additions")
    if cursor.fetchone()[0] == 0:
        default_additions = [
            ("Extra shot", "شوت إضافي"),
            ("Flavor syrub", "شراب نكهة"),
            ("Extra sauce", "صلصة إضافية"),
            ("Ice cream ball", "كرة آيس كريم"),
            ("Extra (Nutella)", "إضافي (نوتيلا)"),
            ("Extra (Lotus)", "إضافي (لوتس)"),
            ("Extra (Pistachio)", "إضافي (فستق)"),
            ("Marchmello", "مارشميلو"),
            ("Whipped cream", "كريمة مخفوقة"),
        ]
        
        cursor.executemany("""
            INSERT INTO product_additions (name)
            VALUES (?)
        """, [(ar_name,) for en_name, ar_name in default_additions])
        
        db.commit()
        print(f"[SUCCESS] Added {len(default_additions)} default additions!")
    
    db.close()
    print("[SUCCESS] Menu initialization complete!")

if __name__ == "__main__":
    init_db()
    # init_menu_data()

