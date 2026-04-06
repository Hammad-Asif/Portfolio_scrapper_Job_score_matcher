"""
Database migration script to add missing columns to the analysis table.
Run this script to update the database schema after adding new fields.
"""
import sqlite3
import os

# Get the database path from the config
DB_PATH = os.path.join(os.path.dirname(__file__), "content_api.db")

def migrate():
    """Add missing columns to the analysis table."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if the analysis table exists
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='analysis'")
    table_exists = cursor.fetchone() is not None
    
    if not table_exists:
        print("Analysis table does not exist. Creating table...")
        cursor.execute("""
            CREATE TABLE analysis (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                input_type TEXT NOT NULL,
                input_data TEXT NOT NULL,
                output_json TEXT,
                portfolio_data TEXT,
                job_description TEXT,
                sentiment_result TEXT,
                match_score REAL,
                portfolio_score TEXT,
                job_description_score TEXT,
                portfolio_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Created analysis table with all columns.")
    else:
        # Table exists, check for missing columns
        cursor.execute("PRAGMA table_info(analysis)")
        columns = [row[1] for row in cursor.fetchall()]
        
        new_columns = [
            ("portfolio_data", "TEXT"),
            ("job_description", "TEXT"),
            ("sentiment_result", "TEXT"),
            ("match_score", "REAL"),
            ("portfolio_score", "TEXT"),
            ("job_description_score", "TEXT"),
            ("portfolio_url", "TEXT"),
        ]
        
        added = False
        for col_name, col_type in new_columns:
            if col_name not in columns:
                print(f"Adding column: {col_name} ({col_type})")
                cursor.execute(f"ALTER TABLE analysis ADD COLUMN {col_name} {col_type}")
                added = True
        
        if not added:
            print("All columns already exist. No migration needed.")
        else:
            print("Migration completed successfully.")
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    print(f"Using database: {DB_PATH}")
    migrate()