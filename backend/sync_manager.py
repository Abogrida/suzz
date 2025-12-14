import os
import sys
import time
import uuid
import threading
from datetime import datetime
import traceback
import sqlite3
import psycopg2
from psycopg2.extras import RealDictCursor

# Ensure backend package is importable
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.db import get_db_connection

class SyncManager:
    def __init__(self):
        self.is_running = False
        self.interval = 30  # Sync every 30 seconds
        self._stop_event = threading.Event()
        
    def start_background_sync(self):
        """Start the sync process in a background thread"""
        if self.is_running:
            return
        
        self.is_running = True
        self._stop_event.clear()
        thread = threading.Thread(target=self._run_loop, daemon=True)
        thread.start()
        print("Sync Manager started in background...")

    def stop(self):
        """Stop the background sync"""
        self.is_running = False
        self._stop_event.set()

    def _run_loop(self):
        """Main sync loop"""
        while self.is_running and not self._stop_event.is_set():
            try:
                self.sync_now()
            except Exception as e:
                print(f"Error in sync loop: {e}")
                traceback.print_exc()
            
            # Wait for interval or stop event
            self._stop_event.wait(self.interval)

    def sync_now(self):
        """Perform immediate synchronization"""
        # 1. Check Internet/Cloud Connection
        cloud_conn = get_db_connection(use_cloud=True)
        if not cloud_conn:
            print("Sync skipped: No cloud connection.")
            return

        print(f"[{datetime.now()}] Starting Sync...")
        
        try:
            # 2. Push Local Changes to Cloud
            self._push_local_changes(cloud_conn)
            
            # 3. Pull Cloud Changes to Local
            self._pull_cloud_changes(cloud_conn)
            
            print(f"[{datetime.now()}] Sync Completed Successfully.")
            
        except Exception as e:
            print(f"Sync Failed: {e}")
            traceback.print_exc()
        finally:
            if cloud_conn:
                cloud_conn.close()

    def _push_local_changes(self, cloud_conn):
        """Push items with sync_status='pending' to Cloud"""
        local_conn = get_db_connection(use_cloud=False)
        tables = ['categories', 'products', 'orders', 'invoices', 'shifts', 'order_items']
        
        try:
            cloud_cursor = cloud_conn.cursor()
            
            for table in tables:
                # Find pending items
                local_cursor = local_conn.execute(f"SELECT * FROM {table} WHERE sync_status = 'pending'")
                pending_items = local_cursor.fetchall()
                
                if not pending_items:
                    continue
                    
                print(f"Pushing {len(pending_items)} items from {table}...")
                
                for item in pending_items:
                    item_dict = dict(item)
                    
                    # Ensure UUID exists
                    row_uuid = item_dict.get('uuid')
                    row_id = item_dict.get('id')
                    
                    if not row_uuid:
                        row_uuid = str(uuid.uuid4())
                        # Update local UUID instantly
                        local_conn.execute(f"UPDATE {table} SET uuid = ? WHERE id = ?", (row_uuid, row_id))
                        item_dict['uuid'] = row_uuid

                    # Prepare data for Cloud Upsert
                    # Remove local-specific id (let cloud generate its own serial id) or map it?
                    # Better strategy: Identify by UUID on Cloud.
                    
                    # Remove keys that shouldn't be pushed directly or handled differently
                    data_to_push = {k: v for k, v in item_dict.items() if k not in ['id', 'sync_status']}
                    data_to_push['sync_status'] = 'synced'
                    # data_to_push['last_updated'] = datetime.now() # Keep original timestamp or update? Keep original.
                    
                    columns = list(data_to_push.keys())
                    placeholders = "%s"  # Postgres placeholder
                    
                    # Check if exists on cloud by UUID
                    cloud_cursor.execute(f"SELECT id FROM {table} WHERE uuid = %s", (row_uuid,))
                    exists = cloud_cursor.fetchone()
                    
                    if exists:
                        # UPDATE
                        set_clause = ", ".join([f"{col} = %s" for col in columns])
                        values = list(data_to_push.values()) + [row_uuid]
                        query = f"UPDATE {table} SET {set_clause} WHERE uuid = %s"
                        cloud_cursor.execute(query, values)
                    else:
                        # INSERT
                        col_names = ", ".join(columns)
                        val_placeholders = ", ".join(["%s"] * len(columns))
                        values = list(data_to_push.values())
                        query = f"INSERT INTO {table} ({col_names}) VALUES ({val_placeholders})"
                        cloud_cursor.execute(query, values)
                    
                    # Mark as synced locally
                    local_conn.execute(f"UPDATE {table} SET sync_status = 'synced' WHERE id = ?", (row_id,))
            
            local_conn.commit()
            cloud_conn.commit()
            
        finally:
            local_conn.close()

    def _pull_cloud_changes(self, cloud_conn):
        """Pull items from Cloud where last_updated > local last_updated"""
        # This requires tracking the 'last synced time' or comparing timestamps.
        # For simplicity in V1: We can check for records modified recently.
        # Efficient way: Save 'last_sync_timestamp' in Settings table.
        
        local_conn = get_db_connection(use_cloud=False)
        
        try:
            # Get last sync time
            cursor = local_conn.execute("SELECT value FROM settings WHERE key = 'last_cloud_sync'")
            row = cursor.fetchone()
            last_sync = row['value'] if row else '2000-01-01 00:00:00'
            
            # Update sync time for next run
            current_sync_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            tables = ['categories', 'products', 'settings'] # Priority tables for pulling configuration
            # Orders/Invoices usually move Local -> Cloud, but handling Cloud -> Local is good for multi-branch.
            
            cloud_cursor = cloud_conn.cursor(cursor_factory=RealDictCursor)
            
            for table in tables:
                # Fetch new/updated from cloud
                cloud_cursor.execute(f"SELECT * FROM {table} WHERE last_updated > %s", (last_sync,))
                updates = cloud_cursor.fetchall()
                
                if not updates:
                    continue
                    
                print(f"Pulling {len(updates)} updates for {table}...")
                
                for item in updates:
                    # Item is a RealDictRow
                    item_uuid = item.get('uuid')
                    if not item_uuid and table == 'settings':
                         # Settings might use 'key' as unique identifier instead of uuid
                         self._upsert_local_setting(local_conn, item)
                         continue
                    
                    if not item_uuid:
                        continue # Skip invalid rows
                        
                    # Check if exists locally
                    local_check = local_conn.execute(f"SELECT id FROM {table} WHERE uuid = ?", (item_uuid,)).fetchone()
                    
                    # Prepare data (convert to match sqlite expectations if needed)
                    # Exclude id to avoid conflict, let sqlite auto-increment
                    data = {k: v for k, v in item.items() if k not in ['id']}
                    data['sync_status'] = 'synced'
                    
                    columns = list(data.keys())
                    values = list(data.values())
                    
                    if local_check:
                        # Update
                        set_clause = ", ".join([f"{col} = ?" for col in columns])
                        query = f"UPDATE {table} SET {set_clause} WHERE uuid = ?"
                        local_conn.execute(query, values + [item_uuid])
                    else:
                        # Insert
                        col_names = ", ".join(columns)
                        placeholders = ", ".join(["?"] * len(columns))
                        query = f"INSERT INTO {table} ({col_names}) VALUES ({placeholders})"
                        local_conn.execute(query, values)

            # Update last_sync timestamp
            local_conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('last_cloud_sync', ?)", (current_sync_time,))
            local_conn.commit()

        finally:
            local_conn.close()

    def _upsert_local_setting(self, conn, item):
        """Special handling for settings table using 'key'"""
        key = item['key']
        value = item['value']
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))

if __name__ == "__main__":
    # Test Run
    manager = SyncManager()
    manager.sync_now()
